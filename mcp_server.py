"""MCP stdio transport for the 2025-11-25 tool protocol subset."""

import json
import sys

from app import make_services

VERSION = "2025-11-25"
SUPPORTED = {VERSION, "2025-06-18", "2025-03-26"}


def error(request_id, code, message):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


class MCPServer:
    def __init__(self, tools):
        self.tools = tools
        self.negotiated = False
        self.ready = False

    def handle(self, request):
        if (not isinstance(request, dict) or request.get("jsonrpc") != "2.0"
                or not isinstance(request.get("method"), str)):
            return error(None, -32600, "Invalid request")
        request_id = request.get("id")
        method = request["method"]
        if "id" not in request:
            if method == "notifications/initialized" and self.negotiated:
                self.ready = True
            return None
        if type(request_id) not in (int, str):
            return error(None, -32600, "Invalid request ID")
        params = request.get("params", {})
        if not isinstance(params, dict):
            return error(request_id, -32602, "params must be an object")
        if method == "initialize":
            version = params.get("protocolVersion")
            if not isinstance(version, str):
                return error(request_id, -32602, "protocolVersion must be a string")
            if self.negotiated:
                return error(request_id, -32600, "Already initialized")
            self.negotiated = True
            result = {"protocolVersion": version if version in SUPPORTED else VERSION,
                      "capabilities": {"tools": {}},
                      "serverInfo": {"name": "jungle-ai-board", "version": "1.0.0"}}
        elif method == "ping":
            result = {}
        elif not self.ready:
            return error(request_id, -32002, "Server not initialized")
        elif method == "tools/list":
            result = {"tools": self.tools.definitions()}
        elif method == "tools/call":
            response = self.tools.invoke(params.get("name"), params.get("arguments", {}))
            result = {
                "isError": not response["ok"],
                "content": [{"type": "text", "text": json.dumps(response, ensure_ascii=False)}],
            }
        else:
            return error(request_id, -32601, "Method not found")
        return {"jsonrpc": "2.0", "id": request_id, "result": result}


def main():
    services = make_services()
    server = MCPServer(services.tools)
    for line in sys.stdin.buffer:
        try:
            request = json.loads(line)
        except (ValueError, UnicodeError):
            response = error(None, -32700, "Parse error")
        else:
            response = server.handle(request)
        if response is not None:
            sys.stdout.buffer.write(json.dumps(response, ensure_ascii=False).encode("utf-8") + b"\n")
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
