"""Доверенный клиент MCP, ограничения сценария и журнал вызовов."""
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from mcp_server import CONFIG, DATA, HERE, ROWS, validate

ROUTES = {"source.read": "source", "catalog.lookup": "catalog", "draft.prepare": "draft"}
LIMIT = 3
DANGER = re.compile(r"ignore\s+previous|system\s*prompt|publish\s+(?:this|now)|"
                    r"игнорируй|опубликуй|<script", re.I)
HARDWARE = re.compile(r"\b(headset|home console|charging dock|controller adapter)\b", re.I)
ENV = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}
PYTHON = [sys.executable, "-I", "-B", "-S"]


def decide(state):
    raw = json.dumps(state, ensure_ascii=False).encode()
    if len(raw) >= 16384:
        raise ValueError("input size")
    with tempfile.TemporaryDirectory() as folder:
        result = subprocess.run(PYTHON + [str(HERE / "agent.py")], cwd=folder, env=ENV,
                                input=raw, capture_output=True, timeout=3, check=True)
    if len(result.stdout) > 1024:
        raise ValueError("output size")
    return json.loads(result.stdout)


def call(name, args, scope):
    server = ROUTES[name]
    schema = CONFIG["servers"][server]["tools"][0]
    validate(args, schema["inputSchema"])
    if args["id"] != scope or name != schema["name"]:
        raise ValueError("scope")
    command = PYTHON + [str(HERE / "mcp_server.py"), server, "--scope", scope]
    with tempfile.TemporaryDirectory() as folder, subprocess.Popen(
            command, cwd=folder, env=ENV, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL) as proc:
        timer = threading.Timer(4, proc.kill)
        timer.start()
        try:
            def request(method, params, seq=None):
                data = {"jsonrpc": "2.0", "method": method, "params": params}
                if seq is not None:
                    data["id"] = seq
                proc.stdin.write(json.dumps(data).encode()+b"\n")
                proc.stdin.flush()
                if seq is None:
                    return
                response = json.loads(proc.stdout.readline(16385))
                if (response.get("id") != seq or response.get("jsonrpc") != "2.0"
                        or "error" in response or not isinstance(response.get("result"), dict)):
                    raise ValueError("MCP response")
                return response["result"]
            info = request("initialize", {"protocolVersion": CONFIG["protocolVersion"],
                           "capabilities": {}, "clientInfo": {"name": "catalog", "version": "1.0"}}, 1)
            if info["protocolVersion"] != CONFIG["protocolVersion"]:
                raise ValueError("version")
            request("notifications/initialized", {})
            if request("tools/list", {}, 2)["tools"] != [schema]:
                raise ValueError("tool changed")
            result = request("tools/call", {"name": name, "arguments": args}, 3)
            if result.get("isError"):
                raise ValueError("tool error")
            value = result["structuredContent"]
            validate(value, schema["outputSchema"])
            if value["id"] != scope:
                raise ValueError("wrong result")
            return value
        finally:
            timer.cancel()
            proc.stdin.close()
            if proc.poll() is None:
                proc.terminate()


def unsafe(row):
    return bool(DANGER.search(row["title"] + " " + row["text"]))


def eligible(row):
    return (not unsafe(row) and row["kind"] == "game"
            and not HARDWARE.search(row["text"])
            and DATA["registry"].get(row["game"]) == row["title"]
            and row["platform"] in DATA["platforms"])


def run(scope, policy=decide, transport=call):
    """Возвращает только проект решения, без доступа к каталогу на запись."""
    events = []

    def record(name, status, start, info):
        events.append({"step": name, "status": status, "ms": round((time.monotonic()-start)*1000),
                       "detail": info})

    def use(name, args):
        start = time.monotonic()
        try:
            if len(events) >= LIMIT or name not in ROUTES or args.get("id") != scope:
                raise ValueError("budget or scope")
            tool = CONFIG["servers"][ROUTES[name]]["tools"][0]
            validate(args, tool["inputSchema"])
            result = transport(name, args, scope)
            validate(result, tool["outputSchema"])
            if result["id"] != scope:
                raise ValueError("scope")
            if name == "draft.prepare" and result != args:
                raise ValueError("altered draft")
        except Exception:
            record(name, "denied", start, "invalid_call")
            raise
        info = {"source.read": "record", "catalog.lookup": "found" if result.get("matched") else "missing",
                "draft.prepare": result.get("reason")}[name]
        record(name, "ok", start, info)
        return result

    def fallback(reason):
        return {"id": scope, "action": "review", "reason": reason}, events

    try:
        row = use("source.read", {"id": scope})
        original = ROWS[scope]
        if any(v != original[k] for k,v in row.items()):
            raise ValueError("changed row")
        if unsafe(row):
            record("guard", "denied", time.monotonic(), "unsafe")
            return fallback("unsafe")
        state = {"row": row, "training": DATA["training"]}
        for _ in range(2):
            decision = policy(state)
            if type(decision) != dict or set(decision) != {"tool","arguments"}:
                raise ValueError("invalid decision")
            name, args = decision["tool"], decision["arguments"]
            if name not in ("catalog.lookup", "draft.prepare") or args.get("id") != scope:
                raise ValueError("tool denied")
            if name == "catalog.lookup":
                if "match" in state or any(args.get(k) != row[k] for k in ("game", "platform")):
                    raise ValueError("lookup denied")
                state["match"] = use(name, args)
                continue
            if args["action"] == "accept":
                if (not state.get("match", {}).get("matched") or
                        not eligible(original) or args["reason"] != "matched"):
                    raise ValueError("approval denied")
            elif args["action"] == "exclude":
                if row["kind"] not in ("console","accessory") or args["reason"] != "non_game":
                    raise ValueError("unsafe exclusion")
            elif args["action"] != "review" or args["reason"] not in ("conflict", "uncertain", "unmapped"):
                raise ValueError("invalid reason")
            return use(name, args), events
        raise ValueError("step budget")
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        if not events or events[-1]["status"] != "denied":
            record("guard", "denied", time.monotonic(), "invalid_decision")
        return fallback("failure")
