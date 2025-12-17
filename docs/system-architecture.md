# System Architecture

**Project:** Dify Facebook Messenger Extension Plugin
**Version:** 0.0.1
**Date:** 2025-12-17

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    Facebook Messenger Platform                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ Send API (for replies)  │  Webhook API (for messages)   │   │
│  └──────────────────────────────────────────────────────────┘   │
└────────────┬────────────────────────────────────────────────────┘
             │
             │ HTTPS
             ↓
┌─────────────────────────────────────────────────────────────────┐
│                 Dify Plugin Framework (Sandbox)                 │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ Webhook Endpoint                                           │ │
│  │ ┌──────────────────────────────────────────────────────┐   │ │
│  │ │  MessengerWebhook Handler                            │   │ │
│  │ │  ├─ GET: Facebook Verification (/messenger/webhook) │   │ │
│  │ │  └─ POST: Message Reception & Processing            │   │ │
│  │ └──────────────────────────────────────────────────────┘   │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ Message Processing Layer (Phase 02-03)                     │ │
│  │ ├─ Conversation State Manager (Storage API)               │ │
│  │ ├─ Dify App Invoker (Reverse Invocation API)             │ │
│  │ └─ Messenger Reply Handler (Send API Client)             │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ Configuration Layer                                        │ │
│  │ ├─ verify_token (Webhook verification)                   │ │
│  │ ├─ page_access_token (Send API auth)                     │ │
│  │ ├─ app_secret (Signature validation)                     │ │
│  │ ├─ dify_app_id (Target app identifier)                   │ │
│  │ └─ dify_app_type (chat or workflow)                      │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐ │
│  │ Storage Layer (10MB persistent storage)                    │ │
│  │ ├─ Conversation Mappings                                  │ │
│  │ └─ Conversation History (Chatflow context)                │ │
│  └────────────────────────────────────────────────────────────┘ │
│                                                                  │
│ Resource Limits:                                                 │
│ • Memory: 256MB                                                 │
│ • Storage: 10MB                                                 │
└─────────────────────────────────────────────────────────────────┘
             ↓ (Dify Reverse Invocation API)
┌─────────────────────────────────────────────────────────────────┐
│                    Dify Platform (Workspace)                    │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │ Chatflow or Workflow App (Target)                        │   │
│  │ ├─ Conversation Context Management                       │   │
│  │ ├─ LLM Integration                                       │   │
│  │ └─ Response Generation                                   │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

## Component Architecture

### 1. Webhook Handler (`MessengerWebhook`)

**Responsibility:** Entry point for all Facebook Messenger events

**Interfaces:**
```python
class MessengerWebhook(Endpoint):
    def _invoke(r: Request, values: Mapping, settings: Mapping) -> Response
    def _handle_verification(r: Request, settings: Mapping) -> Response
    def _handle_webhook(r: Request, settings: Mapping) -> Response
```

**Request Flow:**
1. Facebook sends GET or POST to `/messenger/webhook`
2. Dify framework routes to `MessengerWebhook._invoke()`
3. Method routing:
   - GET → `_handle_verification()` → Token validation → Response
   - POST → `_handle_webhook()` → Signature validation → Processing

**Response Types:**
- **GET Success:** Plain text challenge (200)
- **GET Failure:** Forbidden (403)
- **POST Success:** "EVENT_RECEIVED" plain text (200)
- **POST Errors:** Appropriate error codes (400, 403, 405)

### 2. Signature Validation (`_verify_signature`)

**Responsibility:** Validate Facebook webhook authenticity

**Algorithm:** HMAC-SHA256
```
Expected = "sha256=" + HMAC-SHA256(app_secret, payload)
Valid = constant_time_compare(X-Hub-Signature-256, Expected)
```

**Security Considerations:**
- Uses `hmac.compare_digest()` for timing-attack resistance
- Optional validation (skipped if app_secret not configured)
- Recommended for production environments

**Implementation Location:** `endpoints/messenger_webhook.py`

### 3. Message Extraction (`_extract_messages`)

**Responsibility:** Parse Facebook webhook payload and extract processable messages

**Input:** Facebook webhook JSON payload
```json
{
  "object": "page",
  "entry": [
    {
      "messaging": [
        {
          "sender": {"id": "user_id"},
          "recipient": {"id": "page_id"},
          "message": {"text": "Hello", "mid": "msg_id"},
          "postback": {"payload": "btn_click", "title": "Button"}
        }
      ]
    }
  ]
}
```

**Processing:**
- Validates `object === "page"`
- Iterates through entries and messaging events
- Filters out:
  - Echo events (`message.is_echo`)
  - Delivery confirmations
  - Read confirmations
- Extracts:
  - Text messages → `{"type": "text", "sender_id", "recipient_id", "text", "message_id"}`
  - Postbacks → `{"type": "postback", "sender_id", "recipient_id", "payload", "title"}`

**Output:** Normalized message list ready for processing

### 4. Configuration Management

**Source:** `group/messenger.yaml`

**Fields:**
```yaml
verify_token        # Required: Webhook verification token
page_access_token   # Required: Facebook Send API authentication
app_secret          # Optional: HMAC-SHA256 validation
dify_app_id        # Required: Target Dify app identifier
dify_app_type      # Required: "chat" (Chatflow) or "workflow"
```

**Access:** Via `settings` parameter in handler methods

**Security:** All fields stored as secrets (encrypted, never logged)

### 5. Conversation State Management (Phase 02+)

**Responsibility:** Persist conversation context between webhook calls

**Storage Key Pattern:** `messenger_conversation_{facebook_sender_id}`

**Data Structure:**
```python
{
    "facebook_sender_id": "123456789",
    "dify_conversation_id": "uuid-here",
    "created_at": "2025-12-17T10:00:00Z",
    "last_message_at": "2025-12-17T10:05:30Z",
    "message_count": 5
}
```

**Operations:**
- Get conversation_id for sender_id
- Create new conversation if not exists
- Update last message timestamp
- Clean up stale conversations (> 30 days)

### 6. Dify App Invocation (Phase 02+)

**Responsibility:** Invoke Dify Chatflow/Workflow with message

**Modes:**
- **Chatflow:** Pass `conversation_id` for context persistence
- **Workflow:** Single-request processing (no conversation state)

**API Call:**
```
POST /console/api/v1/apps/{app_id}/run
Header: Authorization: Bearer {api_token}
Body: {
    "query": "User message",
    "conversation_id": "uuid" (for Chatflow only),
    "response_mode": "streaming" or "blocking"
}
```

**Response Handling:**
- Collect streaming chunks or blocking response
- Extract final text response
- Handle timeouts (< 30s deadline)
- Handle errors gracefully

### 7. Message Reply (Phase 03)

**Responsibility:** Send response back to Facebook Messenger

**API Call:**
```
POST https://graph.facebook.com/v18.0/me/messages
Header: Authorization: Bearer {page_access_token}
Body: {
    "recipient": {"id": "{facebook_sender_id}"},
    "message": {
        "text": "Response from AI",
        "quick_replies": [...] (optional)
    }
}
```

**Error Handling:**
- Retry failed sends (exponential backoff)
- Log send errors with context
- Handle rate limiting

## Data Flow Sequence

### Scenario 1: Webhook Verification (GET)

```
1. Facebook Developer Portal → GET /messenger/webhook?hub.mode=subscribe&hub.verify_token=TOKEN&hub.challenge=CHALLENGE
2. MessengerWebhook._handle_verification()
3. Retrieve verify_token from settings (messenger.yaml)
4. Compare: token == settings.verify_token
5. If match: Response(challenge, 200)
6. If no match: Response("Forbidden", 403)
```

### Scenario 2: Message Reception (POST)

```
1. Facebook Messenger → User sends "Hello"
2. Facebook → POST /messenger/webhook with event payload
3. MessengerWebhook._handle_webhook()
4. Extract X-Hub-Signature-256 header
5. If app_secret configured: _verify_signature() → HMAC validation
6. Parse JSON payload
7. Validate "object" === "page"
8. _extract_messages() → Extract text message
9. _process_messages() → [Phase 02-03 implementation]
   a. Get/create conversation_id from storage
   b. Invoke Dify app with message
   c. Get response text
   d. Send reply via Facebook Send API
10. Response("EVENT_RECEIVED", 200) to Facebook (< 30 seconds)
```

### Scenario 3: Conversation Context (Chatflow)

```
1. User 1 (ID: 111) → Message: "My name is Alice"
2. Plugin stores: conversation_id_1 → dify_conversation_id_a
3. Dify: LLM response: "Nice to meet you, Alice!"
4. Plugin replies to user

5. User 1 (ID: 111) → Message: "What's my name?" (later)
6. Plugin retrieves: conversation_id_1 from storage
7. Dify (with context): LLM response: "Your name is Alice!"
8. Context from previous message is maintained
```

## Integration Points

### Facebook Messenger Platform
- **Receive:** Webhooks (POST to `/messenger/webhook`)
- **Send:** Send API (POST to `graph.facebook.com/me/messages`)
- **Verify:** Webhook verification (GET `/messenger/webhook`)

### Dify Platform
- **Invoke:** Reverse invocation API (POST `/console/api/v1/apps/{id}/run`)
- **Storage:** Plugin storage API (up to 10MB persistent)
- **Configuration:** Settings group (messenger.yaml)

### Facebook Developer Portal
- **Setup:** Generate page_access_token, app_secret, verify_token
- **Configuration:** Set webhook URL, verify_token, subscribe to events
- **Monitoring:** View webhook logs and test events

## Deployment Architecture

### Plugin Installation Flow

```
1. User accesses Dify workspace
2. User browses extensions/plugins
3. User installs "Dify Facebook Messenger Plugin"
4. Plugin deployed to isolated sandbox:
   - 256MB memory allocation
   - 10MB storage allocation
   - Endpoint enabled (/messenger/webhook)
5. User configures settings via UI:
   - verify_token
   - page_access_token
   - app_secret (optional)
   - dify_app_id
   - dify_app_type
6. User connects Facebook Page via Developer Portal
7. Webhook verified and ready
8. Messages flow: Facebook → Plugin → Dify → Facebook
```

## Performance Characteristics

### Timeline Budget (< 30 seconds Facebook requirement)

```
Facebook webhook POST → Plugin: ~50ms
├─ Request parsing: ~10ms
├─ Signature validation: ~20ms
├─ Message extraction: ~20ms
└─ Response sent to Facebook: ~100ms (< 30 seconds total)

Plugin → Dify Invocation: ~0-5000ms (background, doesn't block response)
├─ Storage lookup/update: ~50ms
├─ Dify API call: ~2000-5000ms (depends on LLM)
├─ Parse response: ~50ms
└─ Facebook Send API: ~500ms

Total user-facing latency: ~2.5-5.5 seconds (message sent after webhook returns)
```

### Scalability

- **Concurrent Users:** Supports 100+ simultaneous conversations
- **Message Rate:** Handles typical message volume (< 1000 msg/min per page)
- **Storage:** 10MB supports ~10,000 conversations (1KB per conversation metadata)
- **Horizontal Scaling:** Stateless design allows multiple plugin instances

## Security Model

### Authentication
- **Facebook:** Signature validation (X-Hub-Signature-256)
- **Dify:** API token from settings
- **Internal:** Settings-based configuration

### Authorization
- **Facebook:** Verify token for webhook setup
- **Dify:** App ID must be in same workspace
- **User:** Can only configure plugin they have access to

### Data Protection
- **Secrets:** All tokens stored encrypted (secret-input fields)
- **Transit:** HTTPS for all external API calls
- **Storage:** Isolated 10MB storage per plugin instance
- **Logs:** Secrets never included in logs

## Failure Modes & Handling

### Partial Failure Scenarios

| Scenario | Handling |
|----------|----------|
| Invalid signature | Reject webhook (403) |
| Malformed JSON | Reject webhook (400) |
| Dify app unavailable | Retry with backoff, notify user |
| Facebook Send API fails | Retry, log error, skip reply |
| Storage quota exceeded | Clean up old conversations |
| Configuration missing | Return 500 error, require setup |
| Webhook timeout (>30s) | Facebook retries 3 times |

## Future Extensions

### Phase 04+

1. **Conversation Management UI:** View/delete conversations
2. **Message Filtering:** Advanced filtering and routing
3. **A/B Testing:** Route to different Dify apps
4. **Analytics:** Message volume, response time tracking
5. **Webhooks to Dify:** Send Facebook events to Dify workflows
6. **Multi-app Support:** Route based on message content
7. **Carousel/Template Support:** Rich message formatting
8. **Media Handling:** Image/video attachment support

## Technical Debt & Improvements

- [ ] Comprehensive test coverage
- [ ] Integration tests with real Facebook API
- [ ] Error recovery and circuit breaker patterns
- [ ] Message queue for high-volume scenarios
- [ ] Conversation cleanup and archival
- [ ] Performance monitoring and metrics
- [ ] Documentation and setup guides
- [ ] Development and production environment separation
