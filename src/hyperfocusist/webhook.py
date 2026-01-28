"""
Webhook server for real-time Hyperfocus updates.

This module provides a Flask server that listens for Todoist webhooks
and automatically updates Hyperfocus labels when tasks change.

To use webhooks:
1. Run the webhook server: hyperfocusist webhook --port 8080
2. Expose it publicly (e.g., using ngrok: ngrok http 8080)
3. Register the webhook URL in Todoist App Console:
   https://developer.todoist.com/appconsole.html
"""

import hashlib
import hmac
import os
from typing import Optional

from flask import Flask, request, jsonify
from todoist_api_python.api import TodoistAPI

from .client import TodoistHyperfocusClient


def create_webhook_app(
    api_token: Optional[str] = None,
    client_secret: Optional[str] = None,
) -> Flask:
    """
    Create a Flask app for handling Todoist webhooks.

    Args:
        api_token: Todoist API token (or set TODOIST_API_TOKEN env var)
        client_secret: Todoist client secret for webhook verification
                      (or set TODOIST_CLIENT_SECRET env var)

    Returns:
        Configured Flask application
    """
    app = Flask(__name__)

    # Get configuration from environment if not provided
    api_token = api_token or os.environ.get("TODOIST_API_TOKEN")
    client_secret = client_secret or os.environ.get("TODOIST_CLIENT_SECRET")

    if not api_token:
        raise ValueError("TODOIST_API_TOKEN environment variable required")

    # Initialize client
    client = TodoistHyperfocusClient(api_token=api_token)

    def verify_webhook(payload: bytes, signature: str) -> bool:
        """Verify webhook signature from Todoist."""
        if not client_secret:
            # If no client secret, skip verification (not recommended for production)
            return True

        expected = hmac.new(
            client_secret.encode(),
            payload,
            hashlib.sha256,
        ).hexdigest()

        return hmac.compare_digest(signature, expected)

    @app.route("/health", methods=["GET"])
    def health():
        """Health check endpoint."""
        return jsonify({"status": "ok", "service": "hyperfocusist"})

    @app.route("/webhook", methods=["POST"])
    def webhook():
        """
        Handle Todoist webhook events.

        Todoist sends webhooks for:
        - item:added - Task created
        - item:updated - Task modified
        - item:completed - Task completed
        - item:uncompleted - Task uncompleted
        - item:deleted - Task deleted
        """
        # Verify signature if client secret is configured
        signature = request.headers.get("X-Todoist-Hmac-SHA256", "")
        if client_secret and not verify_webhook(request.data, signature):
            return jsonify({"error": "Invalid signature"}), 401

        # Parse webhook payload
        try:
            data = request.json
        except Exception:
            return jsonify({"error": "Invalid JSON"}), 400

        event_name = data.get("event_name", "")
        event_data = data.get("event_data", {})

        # Handle relevant events
        if event_name in ("item:added", "item:updated", "item:uncompleted"):
            task_id = event_data.get("id")
            if task_id:
                try:
                    # Fetch the full task and update its Hyperfocus labels
                    api = TodoistAPI(api_token)
                    task = api.get_task(task_id)
                    client.sync_task(task, force=True)
                    return jsonify({
                        "status": "ok",
                        "action": "updated",
                        "task_id": task_id,
                    })
                except Exception as e:
                    return jsonify({
                        "status": "error",
                        "error": str(e),
                    }), 500

        elif event_name == "item:completed":
            # Optionally remove Hyperfocus labels from completed tasks
            task_id = event_data.get("id")
            return jsonify({
                "status": "ok",
                "action": "ignored",
                "reason": "task completed",
            })

        elif event_name == "item:deleted":
            # Clean up state for deleted tasks
            task_id = event_data.get("id")
            if task_id and task_id in client._task_states:
                del client._task_states[task_id]
                client._save_state()
            return jsonify({
                "status": "ok",
                "action": "cleaned_up",
                "task_id": task_id,
            })

        return jsonify({"status": "ok", "action": "ignored"})

    @app.route("/sync", methods=["POST"])
    def manual_sync():
        """
        Trigger a manual sync of all tasks.

        Useful for:
        - Initial setup
        - Recovery from missed webhooks
        - Daily/periodic full sync
        """
        try:
            force = request.args.get("force", "false").lower() == "true"
            result = client.sync_all_tasks(force=force)
            return jsonify({
                "status": "ok",
                "total_tasks": result.total_tasks,
                "updated_tasks": result.updated_tasks,
                "new_tasks": result.new_tasks,
                "unchanged_tasks": result.unchanged_tasks,
                "errors": result.errors,
            })
        except Exception as e:
            return jsonify({"status": "error", "error": str(e)}), 500

    return app


def run_webhook_server(host: str = "0.0.0.0", port: int = 8080):
    """
    Run the webhook server.

    Args:
        host: Host to bind to
        port: Port to listen on
    """
    app = create_webhook_app()
    app.run(host=host, port=port, debug=False)
