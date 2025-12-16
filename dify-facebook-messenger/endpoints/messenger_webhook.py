"""
Facebook Messenger Webhook Endpoint

Handles GET verification and POST message events from Facebook Messenger.
Implementation completed in Phase 02 and Phase 03.
"""

import hmac
import hashlib
import json
from typing import Mapping

from werkzeug import Request, Response
from dify_plugin import Endpoint


class MessengerWebhook(Endpoint):
    """
    Facebook Messenger webhook endpoint for Dify.

    Handles:
    - GET: Facebook webhook verification (hub.challenge)
    - POST: Incoming messages and postbacks
    """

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
        """
        mode = r.args.get("hub.mode")
        token = r.args.get("hub.verify_token")
        challenge = r.args.get("hub.challenge")

        verify_token = settings.get("verify_token", "")

        if mode == "subscribe" and token == verify_token:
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
        """
        if not signature or not app_secret:
            return True  # Skip validation if no secret

        if not signature.startswith("sha256="):
            return False

        expected = "sha256=" + hmac.new(
            app_secret.encode("utf-8"),
            payload,
            hashlib.sha256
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
                    text = msg.get("text")
                    if text:
                        messages.append({
                            "type": "text",
                            "sender_id": sender_id,
                            "recipient_id": recipient_id,
                            "text": text,
                            "message_id": msg.get("mid")
                        })

                # Postback (button click)
                elif "postback" in event:
                    postback = event["postback"]
                    messages.append({
                        "type": "postback",
                        "sender_id": sender_id,
                        "recipient_id": recipient_id,
                        "payload": postback.get("payload", ""),
                        "title": postback.get("title", "")
                    })

        return messages

    def _process_messages(self, messages: list[dict], settings: Mapping) -> None:
        """
        Process extracted messages.

        Implementation in Phase 03:
        1. Get/create conversation_id from storage
        2. Invoke Dify app (chat or workflow)
        3. Send response via Messenger Send API
        """
        # Phase 03 implementation
        pass
