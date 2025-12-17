"""
Facebook Messenger Webhook Endpoint

Handles GET verification and POST message events from Facebook Messenger.
Implementation completed in Phase 02 and Phase 03.
"""

import hmac
import hashlib
import json
import logging
import secrets
from typing import Mapping

import httpx
from werkzeug import Request, Response
from dify_plugin import Endpoint

logger = logging.getLogger(__name__)

# Constants
FACEBOOK_API_VERSION = "v20.0"
HTTPX_TIMEOUT_SECONDS = 10.0
MESSENGER_MAX_MESSAGE_LENGTH = 2000
MAX_INPUT_TEXT_LENGTH = 5000


class MessengerWebhook(Endpoint):
    """
    Facebook Messenger webhook endpoint for Dify.

    Handles:
    - GET: Facebook webhook verification (hub.challenge)
    - POST: Incoming messages and postbacks
    """

    # =========================================================================
    # Utility Methods
    # =========================================================================

    def _mask_id(self, user_id: str) -> str:
        """
        Mask user ID for safe logging (PII protection).

        Args:
            user_id: Facebook PSID or Page ID

        Returns:
            Masked ID like "1234***5678" or "***" if too short
        """
        if not user_id or len(user_id) < 8:
            return "***"
        return f"{user_id[:4]}***{user_id[-4:]}"

    def _validate_text(
        self, text: str | None, max_len: int = MAX_INPUT_TEXT_LENGTH
    ) -> str:
        """
        Validate and sanitize text input.

        Strips whitespace, limits length, removes control characters.

        Args:
            text: Raw input text
            max_len: Maximum allowed length

        Returns:
            Sanitized text string
        """
        if not text:
            return ""
        # Strip whitespace and limit length
        text = text.strip()[:max_len]
        # Remove null bytes and non-printable control characters
        text = "".join(c for c in text if c.isprintable() or c in "\n\r\t")
        return text

    # =========================================================================
    # Main Entry Point
    # =========================================================================

    def _invoke(self, r: Request, values: Mapping, settings: Mapping) -> Response:
        """
        Main entry point for webhook requests.

        Args:
            r: werkzeug Request object
            values: Path parameters from endpoint pattern
            settings: Endpoint group configuration (from messenger.yaml)

        Returns:
            werkzeug Response object
        """
        if r.method == "GET":
            return self._handle_verification(r, settings)
        elif r.method == "POST":
            return self._handle_webhook(r, settings)
        return Response("Method not allowed", status=405)

    def _handle_verification(self, r: Request, settings: Mapping) -> Response:
        """
        Handle Facebook webhook verification (GET request).

        Facebook sends: hub.mode, hub.verify_token, hub.challenge
        We must return hub.challenge if token matches.

        Uses constant-time comparison to prevent timing attacks.
        """
        mode = r.args.get("hub.mode")
        token = r.args.get("hub.verify_token", "")
        challenge = r.args.get("hub.challenge")

        verify_token = settings.get("verify_token", "")

        # Use constant-time comparison to prevent timing attacks
        if mode == "subscribe" and token and verify_token:
            if secrets.compare_digest(token, verify_token):
                return Response(challenge, status=200, content_type="text/plain")

        return Response("Forbidden", status=403)

    def _verify_signature(
        self, payload: bytes, signature: str, app_secret: str
    ) -> bool:
        """
        Validate X-Hub-Signature-256 header using HMAC-SHA256.

        Args:
            payload: Raw request body bytes
            signature: X-Hub-Signature-256 header value
            app_secret: Facebook App Secret

        Returns:
            True if signature valid or no secret configured
            False if signature invalid or missing when secret is configured
        """
        if not app_secret:
            # No secret configured - skip validation (backward compatible)
            # Recommended: Configure app_secret in production
            return True

        if not signature:
            logger.warning("Missing X-Hub-Signature-256 header")
            return False

        if not signature.startswith("sha256="):
            logger.warning("Invalid signature format")
            return False

        expected = "sha256=" + hmac.new(
            app_secret.encode("utf-8"),
            payload,
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(signature, expected)

    def _handle_webhook(self, r: Request, settings: Mapping) -> Response:
        """
        Handle incoming webhook events (POST request).

        Validates signature, parses payload, extracts messages,
        and processes them via Dify.
        """
        payload = r.get_data()
        signature = r.headers.get("X-Hub-Signature-256", "")
        app_secret = settings.get("app_secret", "")

        # Validate signature if app_secret configured
        if app_secret and not self._verify_signature(payload, signature, app_secret):
            return Response("Invalid signature", status=403)

        # Parse JSON payload
        try:
            data = json.loads(payload)
        except json.JSONDecodeError:
            return Response("Invalid JSON", status=400)

        # Must be a page event
        if data.get("object") != "page":
            return Response("Not a page event", status=400)

        # Extract and process messages
        messages = self._extract_messages(data)

        # Respond immediately (Facebook requires < 30s)
        if messages:
            self._process_messages(messages, settings)

        return Response("EVENT_RECEIVED", status=200, content_type="text/plain")

    def _extract_messages(self, data: dict) -> list[dict]:
        """
        Extract processable messages from webhook payload.

        Filters out echo events, delivery/read confirmations.
        Extracts text messages and postback payloads.
        """
        messages = []

        for entry in data.get("entry", []):
            for event in entry.get("messaging", []):
                # Skip echo events
                if event.get("message", {}).get("is_echo"):
                    continue

                # Skip delivery/read confirmations
                if "delivery" in event or "read" in event:
                    continue

                sender_id = event.get("sender", {}).get("id")
                recipient_id = event.get("recipient", {}).get("id")

                if not sender_id:
                    continue

                # Text message
                if "message" in event:
                    msg = event["message"]
                    text = self._validate_text(msg.get("text"))
                    if text:
                        messages.append({
                            "type": "text",
                            "sender_id": sender_id,
                            "recipient_id": recipient_id,
                            "text": text,
                            "message_id": msg.get("mid"),
                        })

                # Postback (button click)
                elif "postback" in event:
                    postback = event["postback"]
                    payload = self._validate_text(
                        postback.get("payload"), max_len=1000
                    )
                    title = self._validate_text(
                        postback.get("title"), max_len=500
                    )
                    if payload or title:
                        messages.append({
                            "type": "postback",
                            "sender_id": sender_id,
                            "recipient_id": recipient_id,
                            "payload": payload,
                            "title": title,
                        })

        return messages

    # =========================================================================
    # Phase 03: Storage, Dify Integration, and Messenger Send API
    # =========================================================================

    def _get_storage_key(self, page_id: str, sender_id: str) -> str:
        """
        Generate storage key for conversation mapping.

        Format: conv:{page_id}:{sender_id}
        This ensures unique keys per page-user pair.
        """
        return f"conv:{page_id}:{sender_id}"

    def _get_conversation_id(self, page_id: str, sender_id: str) -> str | None:
        """
        Retrieve existing conversation_id from Dify storage.

        Args:
            page_id: Facebook Page ID (recipient)
            sender_id: User's PSID

        Returns:
            Existing conversation_id or None if not found
        """
        key = self._get_storage_key(page_id, sender_id)
        try:
            data = self.session.storage.get(key)
            if data:
                return data.decode("utf-8")
        except Exception as e:
            logger.warning("Failed to get conversation_id: %s", e)
        return None

    def _set_conversation_id(
        self, page_id: str, sender_id: str, conv_id: str
    ) -> None:
        """
        Store conversation_id in Dify storage.

        Args:
            page_id: Facebook Page ID (recipient)
            sender_id: User's PSID
            conv_id: Dify conversation ID to persist
        """
        key = self._get_storage_key(page_id, sender_id)
        try:
            self.session.storage.set(key, conv_id.encode("utf-8"))
        except Exception as e:
            logger.warning("Failed to set conversation_id: %s", e)

    def _invoke_dify_app(
        self,
        settings: Mapping,
        user_input: str,
        page_id: str,
        sender_id: str,
    ) -> tuple[str, str | None]:
        """
        Invoke Dify Chatflow or Workflow app.

        Args:
            settings: Endpoint configuration
            user_input: User's message text
            page_id: Facebook Page ID
            sender_id: User's PSID

        Returns:
            Tuple of (response_text, conversation_id or None)
        """
        app_id = settings.get("dify_app_id", "")
        app_type = settings.get("dify_app_type", "chat")

        if not app_id:
            return "Configuration error: Dify App ID not set.", None

        inputs = {"query": user_input}

        try:
            if app_type == "chat":
                return self._invoke_chat_app(app_id, inputs, page_id, sender_id)
            else:
                return self._invoke_workflow_app(app_id, inputs)
        except Exception as e:
            logger.exception("Dify invocation failed")
            return f"Sorry, I couldn't process your message. Please try again later.", None

    def _invoke_chat_app(
        self,
        app_id: str,
        inputs: dict,
        page_id: str,
        sender_id: str,
    ) -> tuple[str, str | None]:
        """
        Invoke Dify Chatflow app with conversation context.

        Maintains conversation history by retrieving and storing
        conversation_id in persistent storage.
        """
        conv_id = self._get_conversation_id(page_id, sender_id)

        result = self.session.app.chat.invoke(
            app_id=app_id,
            inputs=inputs,
            response_mode="blocking",
            conversation_id=conv_id or "",
            files=[],
        )

        answer = result.get("answer", "")
        new_conv_id = result.get("conversation_id")

        return answer, new_conv_id

    def _invoke_workflow_app(
        self, app_id: str, inputs: dict
    ) -> tuple[str, None]:
        """
        Invoke Dify Workflow app.

        Workflows are stateless - no conversation_id tracking needed.
        """
        result = self.session.app.workflow.invoke(
            app_id=app_id,
            inputs=inputs,
            response_mode="blocking",
            files=[],
        )

        # Workflow returns outputs in data.outputs
        data = result.get("data", {})
        outputs = data.get("outputs", {})

        # Try common output keys, fallback to stringified outputs
        answer = (
            outputs.get("text")
            or outputs.get("result")
            or outputs.get("answer")
            or outputs.get("output")
        )

        if not answer and outputs:
            # If no standard key found, use first non-empty value
            for value in outputs.values():
                if value:
                    answer = str(value)
                    break

        return answer or "No response generated.", None

    def _send_messenger_reply(
        self,
        recipient_id: str,
        text: str,
        page_access_token: str,
    ) -> bool:
        """
        Send reply via Facebook Messenger Send API.

        Args:
            recipient_id: User's PSID
            text: Message text to send
            page_access_token: Facebook Page Access Token

        Returns:
            True if send successful, False otherwise
        """
        url = f"https://graph.facebook.com/{FACEBOOK_API_VERSION}/me/messages"

        payload = {
            "recipient": {"id": recipient_id},
            "message": {"text": text},
            "access_token": page_access_token,
        }

        try:
            with httpx.Client(timeout=HTTPX_TIMEOUT_SECONDS) as client:
                response = client.post(url, json=payload)
                if response.status_code != 200:
                    logger.warning(
                        "Send API returned %s: %s",
                        response.status_code,
                        response.text,
                    )
                return response.status_code == 200
        except httpx.TimeoutException:
            logger.warning(
                "Send API timeout for recipient %s", self._mask_id(recipient_id)
            )
            return False
        except Exception as e:
            logger.exception("Send API error")
            return False

    def _split_message(
        self, text: str, max_length: int = MESSENGER_MAX_MESSAGE_LENGTH
    ) -> list[str]:
        """
        Split long messages into chunks for Messenger.

        Messenger has a 2000 character limit per message.
        Splits at word boundaries when possible.

        Args:
            text: Full message text
            max_length: Maximum characters per chunk

        Returns:
            List of message chunks
        """
        if not text:
            return []

        if len(text) <= max_length:
            return [text]

        chunks = []
        remaining = text

        while remaining:
            if len(remaining) <= max_length:
                chunks.append(remaining)
                break

            # Find last space within limit for clean break
            split_at = remaining.rfind(" ", 0, max_length)
            if split_at <= 0:
                # No space found, force split at max_length
                split_at = max_length

            chunks.append(remaining[:split_at].rstrip())
            remaining = remaining[split_at:].lstrip()

        return chunks

    def _process_messages(self, messages: list[dict], settings: Mapping) -> None:
        """
        Process extracted messages: invoke Dify, send reply.

        Orchestrates the full message handling flow:
        1. Extract user input from message
        2. Invoke appropriate Dify app (chat or workflow)
        3. Store conversation_id for chat apps
        4. Send response via Messenger Send API
        """
        page_access_token = settings.get("page_access_token", "")

        if not page_access_token:
            logger.error("Page access token not configured")
            return

        for msg in messages:
            sender_id = msg.get("sender_id")
            page_id = msg.get("recipient_id")  # Recipient is the page

            if not sender_id or not page_id:
                continue

            # Extract user input based on message type
            user_input = self._extract_user_input(msg)
            if not user_input:
                continue

            # Invoke Dify app
            response_text, new_conv_id = self._invoke_dify_app(
                settings, user_input, page_id, sender_id
            )

            # Store conversation_id for chat apps (maintains context)
            if new_conv_id:
                self._set_conversation_id(page_id, sender_id, new_conv_id)

            # Send reply to user
            if response_text:
                chunks = self._split_message(response_text)
                for chunk in chunks:
                    success = self._send_messenger_reply(
                        sender_id, chunk, page_access_token
                    )
                    if not success:
                        logger.warning(
                            "Failed to send message chunk to %s",
                            self._mask_id(sender_id),
                        )

    def _extract_user_input(self, msg: dict) -> str:
        """
        Extract user input text from message dict.

        Handles both text messages and postback events.
        """
        if msg["type"] == "text":
            return msg.get("text", "")
        elif msg["type"] == "postback":
            # Use postback payload or title as input
            return msg.get("payload") or msg.get("title", "")
        return ""
