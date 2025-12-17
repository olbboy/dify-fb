# Codebase Summary - Dify Facebook Messenger Extension Plugin

**Project:** Dify Facebook Messenger Extension Plugin
**Version:** 0.0.1
**Status:** Phase 04 - Testing & Deployment (Complete)
**Last Updated:** 2025-12-17

## Project Overview

A Dify plugin that integrates Dify Chatflow/Workflow applications with Facebook Messenger via webhooks. Enables two-way communication: receives messages from Messenger, invokes Dify apps via reverse invocation API, maintains conversation state via storage API, and sends replies through Facebook Send API.

**Supported Languages:**
- English (en_US)
- Simplified Chinese (zh_Hans)
- Portuguese Brazil (pt_BR)
- Japanese (ja_JP)

## Repository Structure

```
dify-facebook-messenger/
├── manifest.yaml                 # Plugin metadata, permissions, resource allocation
├── main.py                       # Entry point (currently minimal)
├── README.md                     # User documentation, setup guide, troubleshooting
├── requirements.txt              # Dependencies (httpx for HTTP requests)
├── .env.example                  # Environment template
├── .gitignore                    # Git ignore rules
├── _assets/
│   └── icon.svg                  # Plugin icon (branding)
├── endpoints/
│   ├── messenger_webhook.py      # Webhook handler (GET/POST)
│   └── messenger_webhook.yaml    # Endpoint configuration
├── group/
│   └── messenger.yaml            # Settings schema (5 required configuration fields)
└── tests/
    ├── __init__.py               # Test package marker
    ├── test_messenger_webhook.py # 41 unit tests for webhook handler
    └── test_payload.json         # Sample Facebook webhook payload for testing
```

## Core Components

### 1. Plugin Configuration (manifest.yaml)

- **Type:** Extension plugin for Dify
- **Resource Allocation:** 256MB memory, 10MB storage
- **Permissions:**
  - Storage API enabled (10MB)
  - Endpoint API enabled (webhook support)
- **Endpoint:** `/messenger/webhook` (GET/POST)

### 2. Settings Schema (messenger.yaml)

Five configuration fields required for deployment:

1. **verify_token** (secret-input, required)
   - Facebook webhook verification token
   - Must match value in Facebook Developer Portal
   - Used in GET requests for webhook setup

2. **page_access_token** (secret-input, required)
   - Facebook Page Access Token
   - Used with Send API to reply to messages
   - Generated from Facebook Developer Portal

3. **app_secret** (secret-input, optional)
   - Facebook App Secret
   - Enables X-Hub-Signature-256 validation
   - Recommended for production security

4. **dify_app_id** (text-input, required)
   - Target Dify Chatflow or Workflow app ID
   - Must be in same workspace as plugin

5. **dify_app_type** (select, required)
   - Options: "chat" (Chatflow) or "workflow"
   - Chatflow: maintains conversation context
   - Workflow: processes single requests

### 3. Webhook Endpoint (messenger_webhook.py)

**Purpose:** Handle Facebook Messenger webhook events

**Request Types:**

- **GET:** Facebook webhook verification
  - Validates hub.verify_token against settings
  - Returns hub.challenge on success
  - Used during initial Facebook app setup

- **POST:** Incoming messages and events
  - Validates X-Hub-Signature-256 if app_secret configured
  - Extracts text messages and postback events
  - Filters out echo events, delivery/read confirmations
  - Responds with "EVENT_RECEIVED" (required < 30s)

**Message Processing:**

- Extracts sender_id, recipient_id, message type, content
- Supports: Text messages, postback events (button clicks)
- Returns standardized message objects with:
  - type: "text" or "postback"
  - sender_id, recipient_id
  - text (for text messages) or payload + title (for postbacks)
  - message_id: Unique message identifier

**Implementation Status:**
- Phase 01: Webhook scaffold, verification, signature validation
- Phase 02: Message extraction complete
- Phase 03: Message processing (Dify invocation, storage, reply sending) - TODO
- Phase 04: Testing & Deployment complete

## Testing & Quality Assurance

### Test Coverage

**Test Suite:** `tests/test_messenger_webhook.py`
- **Total Unit Tests:** 41 tests
- **Coverage Areas:** Webhook verification, signature validation, message extraction, message splitting, input validation
- **Test Framework:** Python unittest

**Test Classes & Test Counts:**

1. **TestMessengerWebhookVerification** (4 tests)
   - GET webhook verification with valid token
   - Verification failure with wrong token
   - Verification failure with wrong mode
   - Verification failure with missing token

2. **TestSignatureValidation** (5 tests)
   - Valid HMAC-SHA256 signature validation
   - Invalid signature rejection
   - Missing signature handling with app_secret
   - No signature required when app_secret absent
   - Wrong signature format rejection

3. **TestMessageExtraction** (8 tests)
   - Text message extraction with metadata
   - Postback event extraction (button clicks)
   - Echo event filtering
   - Delivery confirmation filtering
   - Read receipt filtering
   - Messages with missing sender skipping
   - Multiple messages in single payload

4. **TestMessageSplitting** (5 tests)
   - Short messages without splitting
   - Long message splitting at word boundaries
   - Empty message handling
   - Messages at exact length limit
   - Long text without spaces (forced split)

5. **TestInputValidation** (7 tests)
   - Normal text pass-through
   - Whitespace stripping
   - Text length limiting
   - Control character removal
   - Newline preservation
   - None input handling
   - Empty string handling

6. **TestIdMasking** (4 tests)
   - Long ID masking (first 4 + last 4 chars)
   - Short ID masking
   - Empty ID masking
   - None ID masking

7. **TestUserInputExtraction** (4 tests)
   - Text message input extraction
   - Postback payload extraction
   - Postback title fallback
   - Unknown message type handling

8. **TestStorageKey** (1 test)
   - Storage key format validation (conv:page_id:sender_id)

9. **TestConstants** (4 tests)
   - Facebook API version format check
   - HTTP timeout reasonableness
   - Message length limit compliance
   - Input text length limit validation

### Test Payload

**File:** `tests/test_payload.json`
- Sample Facebook Messenger webhook POST payload
- Contains single text message with sender/recipient IDs
- Used for manual testing and integration validation

### Running Tests

```bash
cd dify-facebook-messenger
python -m pytest tests/ -v      # Verbose output
python -m pytest tests/ --cov   # With coverage report
```

## Dependencies

**requirements.txt:**
- httpx: HTTP client library for async/sync API calls

**Python Version:** 3.10+ (inferred from project setup)

## Security Features

1. **Webhook Verification:** GET request token validation
2. **Signature Validation:** HMAC-SHA256 (X-Hub-Signature-256) optional but recommended
3. **Secrets Management:** All tokens stored as secret-input fields
4. **Storage API:** Isolated plugin storage for conversation state

## Key Endpoints

- **Webhook URL:** `/messenger/webhook`
  - Method: GET (verification), POST (events)
  - Response: Plain text (verification), JSON (events)
  - Status Codes: 200 (success), 400 (bad request), 403 (forbidden), 405 (method not allowed)

## Configuration Example

```yaml
verify_token: "your_webhook_verify_token_here"
page_access_token: "EAAxxxxxxxxxx..."
app_secret: "app_secret_here"  # Optional
dify_app_id: "app-uuid-here"
dify_app_type: "chat"
```

## Development Phases

**Phase 01 - Complete:**
- Plugin scaffold with manifest.yaml
- Webhook endpoint foundation
- Settings schema with multilingual support
- Signature validation framework
- Message extraction logic

**Phase 02 - In Progress/Planned:**
- Integration with Dify reverse invocation API
- Storage API for conversation state persistence

**Phase 03 - Planned:**
- Full message processing pipeline
- Facebook Send API integration
- Response handling and error recovery

## File Metrics

- **Total Files:** 16
- **Source Files:** 9
- **Test Files:** 3
- **Documentation Files:** 2 (README.md, manifest.yaml)
- **Test Lines:** 540 (test_messenger_webhook.py)
- **Largest Files:** messenger.yaml (1,242 tokens), messenger_webhook.py (1,185 tokens), test_messenger_webhook.py (3,780 tokens)

## Next Steps (Phase 05+)

1. Complete Phases 02-03 implementation (message processing, reply handling)
2. Integration testing with live Facebook Messenger account
3. Deployment validation in production Dify instance
4. User acceptance testing with sample Dify apps
5. Performance benchmarking under load
6. Documentation updates post-deployment
7. CI/CD pipeline refinement for automated testing
