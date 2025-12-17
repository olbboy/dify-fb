"""
Dify Facebook Messenger Plugin

Integrates Dify Chatflow/Workflow apps with Facebook Messenger via webhooks.
Receives messages from Messenger, invokes Dify apps via reverse invocation API,
persists conversation state via storage API, and replies via Facebook Send API.

Author: dify-community
Version: 0.0.1
"""

from dify_plugin import Plugin

# Create plugin instance - registers all endpoints defined in manifest.yaml
plugin = Plugin()

if __name__ == "__main__":
    plugin.run()
