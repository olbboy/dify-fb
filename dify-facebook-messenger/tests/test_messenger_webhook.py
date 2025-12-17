"""
Unit tests for MessengerWebhook endpoint.

Tests cover:
- GET webhook verification
- POST webhook handling
- Signature validation
- Message extraction
- Message splitting
- Input validation
"""

import hashlib
import hmac
import json
import unittest
from unittest.mock import MagicMock, patch, PropertyMock

# Create proper mock for dify_plugin module
import sys


class MockEndpoint:
    """Mock base class for Endpoint."""

    def __init__(self):
        self.session = MagicMock()
        self.session.storage = MagicMock()
        self.session.app = MagicMock()


# Set up the mock module
mock_dify_plugin = MagicMock()
mock_dify_plugin.Endpoint = MockEndpoint
sys.modules['dify_plugin'] = mock_dify_plugin

from endpoints.messenger_webhook import (
    MessengerWebhook,
    FACEBOOK_API_VERSION,
    HTTPX_TIMEOUT_SECONDS,
    MESSENGER_MAX_MESSAGE_LENGTH,
    MAX_INPUT_TEXT_LENGTH,
)


class TestMessengerWebhookVerification(unittest.TestCase):
    """Tests for GET webhook verification."""

    def setUp(self):
        self.webhook = MessengerWebhook()
        self.settings = {"verify_token": "test_token_12345"}

    def test_verification_success(self):
        """Valid token returns challenge."""
        request = MagicMock()
        request.method = "GET"
        request.args = MagicMock()
        request.args.get = lambda k, d="": {
            "hub.mode": "subscribe",
            "hub.verify_token": "test_token_12345",
            "hub.challenge": "challenge_123",
        }.get(k, d)

        response = self.webhook._handle_verification(request, self.settings)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_data(as_text=True), "challenge_123")

    def test_verification_wrong_token(self):
        """Wrong token returns 403."""
        request = MagicMock()
        request.args = MagicMock()
        request.args.get = lambda k, d="": {
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong_token",
            "hub.challenge": "challenge_123",
        }.get(k, d)

        response = self.webhook._handle_verification(request, self.settings)

        self.assertEqual(response.status_code, 403)

    def test_verification_wrong_mode(self):
        """Wrong mode returns 403."""
        request = MagicMock()
        request.args = MagicMock()
        request.args.get = lambda k, d="": {
            "hub.mode": "unsubscribe",
            "hub.verify_token": "test_token_12345",
            "hub.challenge": "challenge_123",
        }.get(k, d)

        response = self.webhook._handle_verification(request, self.settings)

        self.assertEqual(response.status_code, 403)

    def test_verification_missing_token(self):
        """Missing token returns 403."""
        request = MagicMock()
        request.args = MagicMock()
        request.args.get = lambda k, d="": {
            "hub.mode": "subscribe",
            "hub.verify_token": "",
            "hub.challenge": "challenge_123",
        }.get(k, d)

        response = self.webhook._handle_verification(request, self.settings)

        self.assertEqual(response.status_code, 403)


class TestSignatureValidation(unittest.TestCase):
    """Tests for HMAC-SHA256 signature validation."""

    def setUp(self):
        self.webhook = MessengerWebhook()
        self.app_secret = "test_secret_key"
        self.payload = b'{"object": "page"}'

    def _generate_signature(self, payload: bytes, secret: str) -> str:
        """Generate valid signature for testing."""
        sig = hmac.new(
            secret.encode("utf-8"),
            payload,
            hashlib.sha256,
        ).hexdigest()
        return f"sha256={sig}"

    def test_valid_signature(self):
        """Valid signature returns True."""
        signature = self._generate_signature(self.payload, self.app_secret)

        result = self.webhook._verify_signature(
            self.payload, signature, self.app_secret
        )

        self.assertTrue(result)

    def test_invalid_signature(self):
        """Invalid signature returns False."""
        result = self.webhook._verify_signature(
            self.payload, "sha256=invalid", self.app_secret
        )

        self.assertFalse(result)

    def test_missing_signature_with_secret(self):
        """Missing signature with secret configured returns False."""
        result = self.webhook._verify_signature(
            self.payload, "", self.app_secret
        )

        self.assertFalse(result)

    def test_no_secret_configured(self):
        """No secret configured returns True (skip validation)."""
        result = self.webhook._verify_signature(
            self.payload, "", ""
        )

        self.assertTrue(result)

    def test_wrong_signature_format(self):
        """Wrong signature format returns False."""
        result = self.webhook._verify_signature(
            self.payload, "md5=invalid", self.app_secret
        )

        self.assertFalse(result)


class TestMessageExtraction(unittest.TestCase):
    """Tests for message extraction from webhook payload."""

    def setUp(self):
        self.webhook = MessengerWebhook()

    def test_extract_text_message(self):
        """Extract text message from payload."""
        data = {
            "object": "page",
            "entry": [{
                "messaging": [{
                    "sender": {"id": "sender_123"},
                    "recipient": {"id": "page_456"},
                    "message": {
                        "mid": "mid_789",
                        "text": "Hello, world!",
                    },
                }],
            }],
        }

        messages = self.webhook._extract_messages(data)

        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["type"], "text")
        self.assertEqual(messages[0]["sender_id"], "sender_123")
        self.assertEqual(messages[0]["recipient_id"], "page_456")
        self.assertEqual(messages[0]["text"], "Hello, world!")
        self.assertEqual(messages[0]["message_id"], "mid_789")

    def test_extract_postback(self):
        """Extract postback event from payload."""
        data = {
            "object": "page",
            "entry": [{
                "messaging": [{
                    "sender": {"id": "sender_123"},
                    "recipient": {"id": "page_456"},
                    "postback": {
                        "payload": "BUTTON_CLICKED",
                        "title": "Click Me",
                    },
                }],
            }],
        }

        messages = self.webhook._extract_messages(data)

        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["type"], "postback")
        self.assertEqual(messages[0]["payload"], "BUTTON_CLICKED")
        self.assertEqual(messages[0]["title"], "Click Me")

    def test_skip_echo_event(self):
        """Echo events are filtered out."""
        data = {
            "object": "page",
            "entry": [{
                "messaging": [{
                    "sender": {"id": "page_456"},
                    "recipient": {"id": "sender_123"},
                    "message": {
                        "is_echo": True,
                        "text": "Echo message",
                    },
                }],
            }],
        }

        messages = self.webhook._extract_messages(data)

        self.assertEqual(len(messages), 0)

    def test_skip_delivery_event(self):
        """Delivery events are filtered out."""
        data = {
            "object": "page",
            "entry": [{
                "messaging": [{
                    "sender": {"id": "sender_123"},
                    "recipient": {"id": "page_456"},
                    "delivery": {"mids": ["mid_123"]},
                }],
            }],
        }

        messages = self.webhook._extract_messages(data)

        self.assertEqual(len(messages), 0)

    def test_skip_read_event(self):
        """Read events are filtered out."""
        data = {
            "object": "page",
            "entry": [{
                "messaging": [{
                    "sender": {"id": "sender_123"},
                    "recipient": {"id": "page_456"},
                    "read": {"watermark": 123456789},
                }],
            }],
        }

        messages = self.webhook._extract_messages(data)

        self.assertEqual(len(messages), 0)

    def test_skip_missing_sender(self):
        """Messages without sender are skipped."""
        data = {
            "object": "page",
            "entry": [{
                "messaging": [{
                    "recipient": {"id": "page_456"},
                    "message": {"text": "No sender"},
                }],
            }],
        }

        messages = self.webhook._extract_messages(data)

        self.assertEqual(len(messages), 0)

    def test_multiple_messages(self):
        """Extract multiple messages from single payload."""
        data = {
            "object": "page",
            "entry": [{
                "messaging": [
                    {
                        "sender": {"id": "sender_1"},
                        "recipient": {"id": "page_456"},
                        "message": {"text": "Message 1"},
                    },
                    {
                        "sender": {"id": "sender_2"},
                        "recipient": {"id": "page_456"},
                        "message": {"text": "Message 2"},
                    },
                ],
            }],
        }

        messages = self.webhook._extract_messages(data)

        self.assertEqual(len(messages), 2)


class TestMessageSplitting(unittest.TestCase):
    """Tests for message splitting functionality."""

    def setUp(self):
        self.webhook = MessengerWebhook()

    def test_short_message_no_split(self):
        """Short messages returned as single chunk."""
        text = "Hello, world!"

        chunks = self.webhook._split_message(text)

        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0], text)

    def test_long_message_split(self):
        """Long messages split at word boundaries."""
        text = "word " * 500  # ~2500 chars

        chunks = self.webhook._split_message(text, max_length=100)

        self.assertTrue(all(len(c) <= 100 for c in chunks))
        self.assertTrue(len(chunks) > 1)

    def test_empty_message(self):
        """Empty message returns empty list."""
        chunks = self.webhook._split_message("")

        self.assertEqual(chunks, [])

    def test_exact_length_message(self):
        """Message at exact limit returned as single chunk."""
        text = "x" * 2000

        chunks = self.webhook._split_message(text)

        self.assertEqual(len(chunks), 1)

    def test_no_spaces_forced_split(self):
        """Long text without spaces splits at max_length."""
        text = "x" * 300

        chunks = self.webhook._split_message(text, max_length=100)

        self.assertEqual(len(chunks), 3)
        self.assertEqual(len(chunks[0]), 100)
        self.assertEqual(len(chunks[1]), 100)
        self.assertEqual(len(chunks[2]), 100)


class TestInputValidation(unittest.TestCase):
    """Tests for input validation and sanitization."""

    def setUp(self):
        self.webhook = MessengerWebhook()

    def test_validate_normal_text(self):
        """Normal text passes through."""
        text = "Hello, world!"

        result = self.webhook._validate_text(text)

        self.assertEqual(result, "Hello, world!")

    def test_validate_strips_whitespace(self):
        """Whitespace is stripped."""
        text = "  Hello  "

        result = self.webhook._validate_text(text)

        self.assertEqual(result, "Hello")

    def test_validate_limits_length(self):
        """Long text is truncated."""
        text = "x" * 10000

        result = self.webhook._validate_text(text, max_len=100)

        self.assertEqual(len(result), 100)

    def test_validate_removes_control_chars(self):
        """Control characters removed."""
        text = "Hello\x00World\x1f"

        result = self.webhook._validate_text(text)

        self.assertEqual(result, "HelloWorld")

    def test_validate_preserves_newlines(self):
        """Newlines are preserved."""
        text = "Line1\nLine2\rLine3"

        result = self.webhook._validate_text(text)

        self.assertEqual(result, "Line1\nLine2\rLine3")

    def test_validate_none_input(self):
        """None returns empty string."""
        result = self.webhook._validate_text(None)

        self.assertEqual(result, "")

    def test_validate_empty_string(self):
        """Empty string returns empty string."""
        result = self.webhook._validate_text("")

        self.assertEqual(result, "")


class TestIdMasking(unittest.TestCase):
    """Tests for PII-safe ID masking."""

    def setUp(self):
        self.webhook = MessengerWebhook()

    def test_mask_long_id(self):
        """Long ID is properly masked."""
        user_id = "1234567890"

        result = self.webhook._mask_id(user_id)

        self.assertEqual(result, "1234***7890")

    def test_mask_short_id(self):
        """Short ID returns ***."""
        user_id = "1234"

        result = self.webhook._mask_id(user_id)

        self.assertEqual(result, "***")

    def test_mask_empty_id(self):
        """Empty ID returns ***."""
        result = self.webhook._mask_id("")

        self.assertEqual(result, "***")

    def test_mask_none_id(self):
        """None returns ***."""
        result = self.webhook._mask_id(None)

        self.assertEqual(result, "***")


class TestUserInputExtraction(unittest.TestCase):
    """Tests for user input extraction."""

    def setUp(self):
        self.webhook = MessengerWebhook()

    def test_extract_text_input(self):
        """Extract text from text message."""
        msg = {"type": "text", "text": "Hello"}

        result = self.webhook._extract_user_input(msg)

        self.assertEqual(result, "Hello")

    def test_extract_postback_payload(self):
        """Extract payload from postback."""
        msg = {"type": "postback", "payload": "ACTION", "title": "Button"}

        result = self.webhook._extract_user_input(msg)

        self.assertEqual(result, "ACTION")

    def test_extract_postback_title_fallback(self):
        """Fallback to title when payload empty."""
        msg = {"type": "postback", "payload": "", "title": "Button"}

        result = self.webhook._extract_user_input(msg)

        self.assertEqual(result, "Button")

    def test_extract_unknown_type(self):
        """Unknown type returns empty string."""
        msg = {"type": "unknown"}

        result = self.webhook._extract_user_input(msg)

        self.assertEqual(result, "")


class TestStorageKey(unittest.TestCase):
    """Tests for storage key generation."""

    def setUp(self):
        self.webhook = MessengerWebhook()

    def test_storage_key_format(self):
        """Storage key has correct format."""
        key = self.webhook._get_storage_key("page_123", "sender_456")

        self.assertEqual(key, "conv:page_123:sender_456")


class TestConstants(unittest.TestCase):
    """Tests for module constants."""

    def test_facebook_api_version(self):
        """API version is set."""
        self.assertTrue(FACEBOOK_API_VERSION.startswith("v"))

    def test_timeout_reasonable(self):
        """Timeout is reasonable value."""
        self.assertGreater(HTTPX_TIMEOUT_SECONDS, 0)
        self.assertLess(HTTPX_TIMEOUT_SECONDS, 60)

    def test_message_length_limit(self):
        """Message length is Facebook limit."""
        self.assertEqual(MESSENGER_MAX_MESSAGE_LENGTH, 2000)

    def test_input_length_reasonable(self):
        """Input length limit is reasonable."""
        self.assertGreater(MAX_INPUT_TEXT_LENGTH, 0)
        self.assertLess(MAX_INPUT_TEXT_LENGTH, 100000)


if __name__ == "__main__":
    unittest.main()
