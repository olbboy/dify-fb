# Code Standards & Architecture

**Project:** Dify Facebook Messenger Extension Plugin
**Version:** 0.0.1
**Date:** 2025-12-17

## Code Structure

### Directory Layout

```
dify-facebook-messenger/
├── manifest.yaml                 # Plugin metadata
├── main.py                       # Entry point
├── requirements.txt              # Dependencies
├── .env.example                  # Environment template
├── _assets/
│   └── icon.svg                  # Branding asset
├── endpoints/
│   ├── messenger_webhook.py      # Request handlers
│   └── messenger_webhook.yaml    # Endpoint config
└── group/
    └── messenger.yaml            # Settings schema
```

### File Naming Conventions

- **Python files:** snake_case (e.g., `messenger_webhook.py`)
- **YAML files:** snake_case (e.g., `messenger.yaml`)
- **Configuration keys:** snake_case (e.g., `verify_token`)
- **Settings in YAML:** snake_case (e.g., `page_access_token`)

### Variable Naming

- **Environment variables:** UPPER_SNAKE_CASE (e.g., `VERIFY_TOKEN`, `PAGE_ACCESS_TOKEN`)
- **Configuration fields:** snake_case (e.g., `verify_token`, `dify_app_id`)
- **Facebook IDs:** camelCase from API (e.g., `sender_id`, `recipient_id`, `message_id`)
- **Constants:** UPPER_SNAKE_CASE (e.g., `DEFAULT_TIMEOUT`, `MAX_MESSAGE_LENGTH`)

## Python Code Guidelines

### Class Design

```python
class MessengerWebhook(Endpoint):
    """Descriptive class docstring following PEP 257."""

    def _invoke(self, r: Request, values: Mapping, settings: Mapping) -> Response:
        """Main entry point with full type hints."""
        pass

    def _handle_verification(self, r: Request, settings: Mapping) -> Response:
        """Private method for specific functionality."""
        pass

    def _private_helper(self) -> None:
        """Private methods prefixed with underscore."""
        pass
```

**Principles:**
- Public methods for Dify plugin interface
- Private methods (prefixed with `_`) for internal logic
- All methods should have type hints
- Comprehensive docstrings for public methods
- Implementation details in private methods

### Method Documentation

```python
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

    Raises:
        ValueError: If payload is empty
    """
    pass
```

**Standards:**
- Use triple-quoted docstrings
- Include Args, Returns, and Raises sections
- Document type information clearly
- Explain non-obvious logic

### Error Handling

```python
try:
    data = json.loads(payload)
except json.JSONDecodeError as e:
    # Log error with context
    logger.error(f"Invalid JSON in webhook: {str(e)}")
    return Response("Invalid JSON", status=400)
except Exception as e:
    # Catch unexpected errors
    logger.exception(f"Unexpected error processing webhook")
    return Response("Internal server error", status=500)
```

**Standards:**
- Catch specific exceptions first, then general
- Log errors with sufficient context
- Return appropriate HTTP status codes
- Never expose internal errors to users

### Type Hints

```python
from typing import Mapping, Optional, List

def _extract_messages(self, data: dict) -> list[dict]:
    """Extract messages from webhook payload."""
    messages: list[dict] = []
    return messages

def _get_setting(self, settings: Mapping, key: str) -> Optional[str]:
    """Retrieve optional setting with safe default."""
    return settings.get(key)
```

**Standards:**
- Use type hints for all function parameters and returns
- Prefer built-in types (`list`, `dict`) over `List`, `Dict` (Python 3.9+)
- Use `Optional` for nullable values
- Use `Mapping` for read-only dictionaries

## Configuration Standards

### YAML Schema

**messenger.yaml structure:**
```yaml
name: messenger                    # Unique identifier
label:                            # Multilingual label
  en_US: Messenger Settings
  zh_Hans: Messenger 设置
  pt_BR: Configuracoes do Messenger
  ja_JP: Messenger設定

settings:
  - name: setting_name            # Field identifier
    type: secret-input            # Input type
    required: true                # Required flag
    label:                        # Multilingual label
      en_US: Display Name
      zh_Hans: 显示名称
    placeholder:                  # Multilingual placeholder
      en_US: Enter value
      zh_Hans: 输入值
    help:                         # Multilingual help text
      en_US: Detailed help
      zh_Hans: 详细帮助
    default: value               # Optional default (if applicable)
    options:                      # For select fields
      - value: option1
        label:
          en_US: Option 1
          zh_Hans: 选项 1
```

**Supported Input Types:**
- `secret-input` - Passwords, tokens, secrets (masked)
- `text-input` - Short text values
- `select` - Dropdown selection
- `textarea` - Multi-line text
- `number-input` - Numeric values

### YAML Naming Conventions

- Field names: snake_case
- All label/help/placeholder keys: Required in en_US minimum, add other languages
- Config keys match environment variables (UPPER_SNAKE_CASE)

### Environment Template (.env.example)

```bash
# Section Header Comment
# Explanation of setting
SETTING_NAME=

# Another section
# Grouped related settings
RELATED_SETTING_1=
RELATED_SETTING_2=
```

**Standards:**
- Include section headers with uppercase comments
- Provide brief explanation for each setting
- Always leave values empty in .example file
- Match setting names to configuration schema

## Endpoint Configuration

### messenger_webhook.yaml

```yaml
path: /messenger/webhook         # Route pattern
method: GET,POST                 # Supported HTTP methods
extra:
  python:
    source: endpoints/messenger_webhook.py  # Handler class location
```

**Standards:**
- Path should be meaningful and RESTful
- Specify all supported HTTP methods
- Source path relative to plugin root

## Plugin Manifest

### manifest.yaml

```yaml
version: 0.0.1                   # Semantic versioning
type: extension                  # Plugin type
author: dify-community           # Author/organization
name: facebook-messenger         # Unique plugin identifier
label:                           # Multilingual display name
  en_US: Facebook Messenger
  zh_Hans: Facebook Messenger

description:                     # Multilingual description
  en_US: Integration description
  zh_Hans: 集成描述

icon: icon.svg                   # Icon relative path
resource:
  memory: 256                    # Memory in MB
  permission:
    storage:
      enabled: true              # Storage API permission
      size: 10485760            # Size in bytes (10MB)
    endpoint:
      enabled: true              # Endpoint API permission

plugins:
  endpoints:
    - endpoints/messenger_webhook.yaml  # Endpoint configs
```

**Standards:**
- Use semantic versioning (MAJOR.MINOR.PATCH)
- Always provide multilingual labels and descriptions
- Specify resource requirements accurately
- List all required permissions

## Multilingual Standards

All user-facing strings must include translations:

**Supported Languages:**
- en_US - English (default, always required)
- zh_Hans - Simplified Chinese
- pt_BR - Portuguese (Brazil)
- ja_JP - Japanese

**Standards:**
- en_US is fallback default
- Maintain consistency across translations
- Use official terminology for each language
- Keep strings concise and clear

**Example:**
```yaml
label:
  en_US: Facebook Page Access Token
  zh_Hans: Facebook 页面访问令牌
  pt_BR: Token de Acesso da Pagina do Facebook
  ja_JP: Facebookページアクセストークン
```

## API Request/Response Standards

### Message Object Structure

**Extracted Message Format:**
```python
{
    "type": "text" | "postback",
    "sender_id": "123456789",           # Facebook user ID
    "recipient_id": "987654321",        # Facebook page ID
    "message_id": "m_123456",           # Unique message ID
    "text": "User message",             # For text messages
    "payload": "button_payload",        # For postback
    "title": "Button Title"             # For postback
}
```

### HTTP Response Status Codes

- **200 OK:** Successful processing
- **400 Bad Request:** Invalid JSON or payload
- **403 Forbidden:** Verification token mismatch or invalid signature
- **405 Method Not Allowed:** Unsupported HTTP method
- **500 Internal Server Error:** Unexpected server errors

## Testing Standards

### Unit Test Structure

```python
import unittest
from unittest.mock import Mock, patch

class TestMessengerWebhook(unittest.TestCase):
    """Test MessengerWebhook endpoint."""

    def setUp(self):
        """Initialize test fixtures."""
        self.webhook = MessengerWebhook()

    def test_verification_success(self):
        """Test webhook verification with valid token."""
        # Arrange
        # Act
        # Assert
        pass

    def test_verification_invalid_token(self):
        """Test webhook verification with invalid token."""
        pass
```

**Standards:**
- One test class per class under test
- Descriptive test method names (test_* format)
- Follow Arrange-Act-Assert pattern
- Mock external dependencies
- Test both success and failure cases

## Logging Standards

```python
import logging

logger = logging.getLogger(__name__)

logger.debug("Detailed debug information")
logger.info("General informational message")
logger.warning("Warning about potential issues")
logger.error("Error message with context")
logger.exception("Exception with traceback")
```

**Standards:**
- Use module-level logger: `logging.getLogger(__name__)`
- Include relevant context in messages
- Use appropriate log levels
- Include variable values for debugging

## Security Best Practices

1. **Never Log Secrets:** Exclude tokens, app_secret, page_access_token
2. **Validate Input:** Check all incoming webhook data
3. **Sanitize Messages:** Clean user input before processing
4. **Use HTTPS:** Enforce HTTPS for all external API calls
5. **Rate Limit:** Implement backoff for API failures
6. **Secrets Storage:** Use secret-input type for sensitive configuration

## Code Review Checklist

- [ ] Code follows naming conventions
- [ ] Type hints on all functions
- [ ] Docstrings for public methods
- [ ] Error handling with appropriate status codes
- [ ] No secrets in logs or code
- [ ] Multilingual strings complete
- [ ] Unit tests included for new features
- [ ] No hardcoded values (use configuration)
- [ ] Comments explain non-obvious logic
- [ ] Performance considered (< 30s webhook deadline)

## Dependencies Management

**requirements.txt format:**
```
httpx==0.24.0           # Specific version for compatibility
requests>=2.28.0        # Minimum version requirement
dify-plugin             # From Dify framework
```

**Standards:**
- Pin versions for production stability
- Use semantic versioning constraints
- Document why each dependency is needed
- Keep dependencies minimal and lean
