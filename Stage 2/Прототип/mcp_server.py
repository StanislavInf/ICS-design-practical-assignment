"""Три учебных MCP-сервера. Один процесс обслуживает один источник и одну строку."""
import argparse
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / "mcp.json").read_text(encoding="utf-8"))
DATA = json.loads((HERE / "fixtures.json").read_text(encoding="utf-8"))
ROWS = {row["id"]: row for row in DATA["rows"]}


def validate(obj, schema):
    """Подмножество JSON Schema, которое используется в данном манифесте."""
    props = schema["properties"]
    if type(obj) is not dict or set(obj) != set(props):
        raise ValueError("fields")
    for key, field in props.items():
        item = obj[key]
        if type(item) is not {"string": str, "boolean": bool}[field["type"]]:
            raise ValueError("type")
        if "enum" in field and item not in field["enum"]:
            raise ValueError("enum")
        if "pattern" in field and not re.fullmatch(field["pattern"], item):
            raise ValueError("pattern")
        if "maxLength" in field and len(item) > field["maxLength"]:
            raise ValueError("length")


def invoke(server, scope, args):
    row = ROWS[scope]
    if args["id"] != scope:
        raise ValueError("scope")
    if server == "source":
        return {k: row[k] for k in ("id", "title", "game", "platform", "kind", "text")}
    if server == "catalog":
        if any(args[k] != row[k] for k in ("platform", "game")):
            raise ValueError("scope")
        name = DATA["registry"].get(row["game"], "")
        platform = DATA["platforms"].get(row["platform"], "")
        return {"id": scope, "matched": bool(name == row["title"] and platform),
                "name": name, "device": platform}
    if server == "draft":
        return args
    raise ValueError("server")


class Session:
    def __init__(self, server, scope):
        self.server, self.scope = server, scope
        self.tool = CONFIG["servers"][server]["tools"][0]
        self.phase = "start"

    def dispatch(self, request):
        if type(request) is not dict or request.get("jsonrpc") != "2.0":
            return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid Request"}}
        method = request.get("method")
        args = request.get("params", {})
        if "id" not in request:
            if method == "notifications/initialized" and self.phase == "init":
                self.phase = "ready"
            return None
        reply = {"jsonrpc": "2.0", "id": request["id"]}

        def error(code, msg):
            return dict(reply, error={"code": code, "message": msg})

        if method == "ping":
            result = {}
        elif method == "initialize" and self.phase == "start":
            if not isinstance(args, dict) or not all(k in args for k in ("clientInfo", "capabilities", "protocolVersion")):
                return error(-32602, "Invalid params")
            self.phase = "init"
            result = {"protocolVersion": CONFIG["protocolVersion"], "capabilities": {"tools": {}},
                      "serverInfo": {"name": "games-" + self.server, "version": "1.0"}}
        elif self.phase != "ready":
            return error(-32600, "Not initialized")
        elif method == "tools/list":
            result = {"tools": [self.tool]}
        elif method == "tools/call":
            if not isinstance(args, dict) or args.get("name") != self.tool["name"]:
                return error(-32602, "Unknown tool")
            try:
                validate(args.get("arguments"), self.tool["inputSchema"])
                val = invoke(self.server, self.scope, args["arguments"])
                validate(val, self.tool["outputSchema"])
            except (KeyError, ValueError):
                return error(-32602, "Invalid arguments or scope")
            result = {"content": [{"type": "text", "text": json.dumps(val, ensure_ascii=False)}],
                      "structuredContent": val, "isError": False}
        else:
            return error(-32601, "Method not found")
        return dict(reply, result=result)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("server", choices=CONFIG["servers"])
    cli.add_argument("--scope", required=True, choices=ROWS)
    args = cli.parse_args()
    session = Session(args.server, args.scope)
    while line := sys.stdin.buffer.readline(16385):
        if len(line) > 16384:
            break
        try:
            response = session.dispatch(json.loads(line.decode("utf-8")))
        except (ValueError, RecursionError):
            response = {"jsonrpc": "2.0", "id": None,
                        "error": {"code": -32700, "message": "Parse error"}}
        if response is not None:
            print(json.dumps(response), flush=True)


if __name__ == "__main__":
    main()
