import subprocess
import json
import threading
import itertools
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class MCPClient:
    def __init__(self, command: str, args: list[str]):
        self.process = subprocess.Popen(
            [command, *args],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,  # line-buffered
        )

        self._id_gen = itertools.count(1)
        self._pending: Dict[int, Dict[str, Any]] = {}
        self._lock = threading.Lock()
        self._closed = False

        threading.Thread(target=self._read_loop, daemon=True).start()
        threading.Thread(target=self._read_stderr, daemon=True).start()

    # ------------------------
    # I/O loops
    # ------------------------

    def _read_loop(self):
        """Continuously read JSON-RPC messages from MCP stdout."""
        for line in self.process.stdout:
            line = line.strip()
            if not line:
                continue

            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                logger.error("Invalid JSON from MCP: %r", line)
                continue

            msg_id = msg.get("id")
            if msg_id is None:
                logger.debug("MCP notification: %s", msg)
                continue

            with self._lock:
                entry = self._pending.get(msg_id)

            if not entry:
                logger.warning("No pending request for id=%s", msg_id)
                continue

            entry["response"] = msg
            entry["event"].set()

    def _read_stderr(self):
        for line in self.process.stderr:
            logger.error("[MCP STDERR] %s", line.rstrip())

    # ------------------------
    # JSON-RPC
    # ------------------------

    def _send(self, payload: dict):
        if self.process.poll() is not None:
            raise RuntimeError(
                f"MCP server exited with code {self.process.returncode}"
            )

        self.process.stdin.write(json.dumps(payload) + "\n")
        self.process.stdin.flush()

    def request(
        self,
        method: str,
        params: Optional[dict] = None,
        timeout: float = 30.0,
    ) -> dict:
        request_id = next(self._id_gen)
        event = threading.Event()

        with self._lock:
            self._pending[request_id] = {"event": event, "response": None}

        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
        }
        if params is not None:
            payload["params"] = params

        try:
            self._send(payload)

            if not event.wait(timeout):
                raise TimeoutError(f"Timeout waiting for response to {method}")

            response = self._pending[request_id]["response"]
        finally:
            with self._lock:
                self._pending.pop(request_id, None)

        if "error" in response:
            raise RuntimeError(response["error"])

        return response

    def notify(self, method: str, params: Optional[dict] = None):
        payload = {
            "jsonrpc": "2.0",
            "method": method,
        }
        if params is not None:
            payload["params"] = params

        self._send(payload)

    # ------------------------
    # Lifecycle
    # ------------------------

    def close(self):
        if self._closed:
            return
        self._closed = True

        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()

class MCPSession:
    def __init__(self):
        self.client = MCPClient(
            command="npx",
            args=["playwright", "run-test-mcp-server"],
        )
        self._initialize()

    def _initialize(self):
        self.client.request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {
                    "name": "python-mcp-client",
                    "version": "1.0.0",
                },
            },
        )
        self.client.notify("initialized")

    def list_tools(self):
        resp = self.client.request("tools/list")
        return resp["result"]["tools"]

    def call_tool(self, name: str, arguments: Optional[dict] = None):
        resp = self.client.request(
            "tools/call",
            {"name": name, "arguments": arguments or {}},
        )
        return resp["result"]

    def close(self):
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

# Usage example
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    with MCPSession() as session:
        print("\nAvailable Tools:")
        for tool in session.list_tools():
            print(f"- {tool}")

        # Example tool call
        # result = session.call_tool(
        #     "browser_navigate",
        #     {"url": "https://example.com"},
        # )
        # print("Navigation result:", result)
