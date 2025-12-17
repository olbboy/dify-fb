# Dify Facebook Messenger Plugin

Integrate Dify Chatflow/Workflow apps with Facebook Messenger via webhooks.

## Features

- Receive messages from Facebook Messenger
- Invoke Dify Chatflow apps with conversation context
- Invoke Dify Workflow apps for stateless processing
- Send replies back to Messenger users
- Automatic message chunking for long responses (2000 char limit)
- HMAC-SHA256 signature validation for security
- Postback button support

## Quick Start

### 1. Facebook App Setup

1. Go to [Facebook Developers](https://developers.facebook.com)
2. Create a new app (Business type)
3. Add **Messenger** product
4. Configure webhook:
   - Callback URL: `https://your-dify-instance.com/plugins/messenger/webhook`
   - Verify Token: (your chosen token)
   - Subscriptions: `messages`, `messaging_postbacks`
5. Generate Page Access Token
6. Copy App Secret from Settings > Basic

### 2. Dify Plugin Installation

1. Go to Dify Dashboard > Plugins
2. Click "Install Plugin"
3. Upload `dify-facebook-messenger.difypkg`
4. Configure settings:
   - **Verify Token**: Same as Facebook webhook config
   - **Page Access Token**: From Facebook
   - **App Secret**: From Facebook (recommended)
   - **Dify App ID**: Your target app
   - **App Type**: `chat` or `workflow`
5. Save and enable

### 3. Test

1. Open Messenger
2. Message your Facebook Page
3. Verify response from Dify

## Settings Reference

| Setting | Required | Description |
|---------|----------|-------------|
| Verify Token | Yes | Token for Facebook webhook verification |
| Page Access Token | Yes | Facebook Page token for Send API |
| App Secret | No* | For signature validation (recommended) |
| Dify App ID | Yes | Target Dify app to invoke |
| App Type | Yes | `chat` (stateful) or `workflow` (stateless) |

*Strongly recommended for production to prevent unauthorized webhook calls.

## App Types

### Chatflow (chat)
- Maintains conversation context across messages
- Uses Dify storage for PSID ↔ conversation_id mapping
- Best for: conversational bots, support agents

### Workflow (workflow)
- Stateless processing per message
- No conversation history
- Best for: one-off queries, task automation

## Local Development

```bash
# Clone and setup
cd dify-facebook-messenger
cp .env.example .env
# Edit .env with your credentials

# Install dependencies
pip install -r requirements.txt

# Run locally (requires dify_plugin framework)
python -m main

# Expose via ngrok for HTTPS
ngrok http 5000
```

### Testing Webhook Verification

```bash
# Success case
curl "http://localhost:5000/messenger/webhook?hub.mode=subscribe&hub.verify_token=YOUR_TOKEN&hub.challenge=test123"
# Expected: test123

# Failure case
curl "http://localhost:5000/messenger/webhook?hub.mode=subscribe&hub.verify_token=wrong&hub.challenge=test123"
# Expected: 403
```

### Testing POST Webhook

```bash
curl -X POST http://localhost:5000/messenger/webhook \
  -H "Content-Type: application/json" \
  -d @tests/test_payload.json
# Expected: EVENT_RECEIVED
```

## Running Tests

```bash
cd dify-facebook-messenger
python -m pytest tests/ -v
```

## Architecture

```
Facebook Messenger
        |
        v
[Webhook Endpoint] -----> [Signature Validation]
        |
        v
[Message Extraction] --> Filter echo/delivery/read
        |
        v
[Dify App Invocation]
   |         |
   v         v
[Chat]    [Workflow]
   |         |
   v         v
[Storage]  (stateless)
        |
        v
[Messenger Send API] --> Split if >2000 chars
        |
        v
[User receives reply]
```

## Security

- **Signature Validation**: HMAC-SHA256 when App Secret configured
- **PII Protection**: User IDs masked in logs
- **Input Sanitization**: Text validated and control chars removed
- **Constant-time Comparison**: Prevents timing attacks

## Troubleshooting

| Issue | Solution |
|-------|----------|
| Webhook verification fails | Verify Token must match in both places |
| No response from Dify | Check App ID, ensure app is in same workspace |
| Messages not received | Check Facebook webhook subscriptions |
| Signature validation fails | Verify App Secret is correct |
| Long messages truncated | Plugin auto-splits at 2000 chars |

## Limitations

- Text messages only (no media attachments yet)
- Blocking response mode (no streaming)
- Single page per plugin instance

## Future Enhancements

- Image/video attachment support
- Typing indicators
- Quick replies
- Message templates
- Streaming responses
- Rate limiting

## License

MIT
