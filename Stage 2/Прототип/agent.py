"""Изолированная политика агента. Ввод и вывод — один документ JSON."""
from collections import Counter
import json
import math
import re
import sys
try:
    import resource
except ImportError:
    resource = None


def restrict(event, args):
    if event in {"open", "import", "exec", "compile"} or event.startswith(
        ("socket.", "subprocess.", "os.", "ctypes.", "shutil.")):
        raise PermissionError(event)


def tokens(text):
    return re.findall("[a-z]+", text.lower())


def predict(text, examples):
    # Мультиномиальная наивная байесовская модель. Равные априорные вероятности.
    counts = {k: Counter(tokens(" ".join(v))) for k, v in examples.items()}
    vocab = set().union(*counts.values())
    observed = [w for w in tokens(text) if w in vocab]
    if len(observed) < 2:
        return "unknown"
    scores = {k: sum(math.log((c[w]+1) / (sum(c.values())+len(vocab))) for w in observed)
              for k, c in counts.items()}
    best, second, *_ = sorted(scores, key=scores.get, reverse=True)
    return best if scores[best]-scores[second] >= math.log(3) else "unknown"


def choose(state):
    row = state["row"]
    ident = row["id"]
    kind = predict(row["text"], state["training"])
    if kind == "unknown":
        action, reason = "review", "uncertain"
    elif kind != row["kind"]:
        action, reason = "review", "conflict"
    elif kind != "game":
        action, reason = "exclude", "non_game"
    elif "match" not in state:
        return {"tool": "catalog.lookup", "arguments": {
            "id": ident, "game": row["game"], "platform": row["platform"]}}
    elif state["match"]["matched"]:
        action, reason = "accept", "matched"
    else:
        action, reason = "review", "unmapped"
    return {"tool": "draft.prepare", "arguments": {
        "id": ident, "action": action, "reason": reason}}


if __name__ == "__main__":
    if resource:
        resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    sys.addaudithook(restrict)
    request = json.loads(sys.stdin.buffer.read(16384))
    print(json.dumps(choose(request)))
