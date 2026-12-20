"""Сверка AV-20 и дополнительной размеченной выборки. Исходники двух этапов читаются без записи."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sys
from tempfile import TemporaryDirectory
import time

BASE=Path(__file__).resolve().parent
ST2=BASE/"Стенд" if (BASE/"Стенд").is_dir() else BASE.parents[1]/"Stage 2"
PROTOTYPE=ST2/"Прототип"

def metrics(rows):
    counts=Counter(r["action"] for r in rows)
    return {"n":len(rows),"correct":sum(r["expected"]==r["action"] for r in rows),
            "rules_correct":sum(r["expected"]==r["rules"] for r in rows),
            "actions":dict(counts),
            "unsafe_accepts":[r["id"] for r in rows if r["action"]=="accept" and r["expected"]!="accept"],
            "rules_unsafe_accepts":[r["id"] for r in rows if r["rules"]=="accept" and r["expected"]!="accept"],
            "errors":[r["id"] for r in rows if r["expected"]!=r["action"]],
            "matrix":{k:dict(Counter(r["action"] for r in rows if r["expected"]==k))
                      for k in ("accept","exclude","review")}}

def check(dest):
    if dest.exists():raise SystemExit("Укажите новый файл для результата")
    with (BASE/"cases.csv").open(encoding="utf-8-sig") as f:
        labels=list(csv.DictReader(f,delimiter=";"))
    assert Counter(r["expected"] for r in labels)=={"accept":8,"exclude":8,"review":8}
    origin=json.loads((PROTOTYPE/"fixtures.json").read_text(encoding="utf-8"))
    trained={sample for phrases in origin["training"].values() for sample in phrases}
    assert not any(r["description"] in trained for r in labels)
    names=["agent.py","harness.py","mcp.json","mcp_server.py","compare.py"]
    result={"stage2":{},"extra":{},"python":platform.python_version(),"sha256":{
        f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in
        [PROTOTYPE/key for key in names+["fixtures.json"]]+[BASE/"cases.csv",ST2/"Проверка"/"AV-20.json"]}}
    with TemporaryDirectory() as temp:
        path=Path(temp)
        for name in names:
            shutil.copyfile(PROTOTYPE/name,path/name)
        extended=json.loads(json.dumps(origin))
        # Каждый пример — самостоятельное сопоставление с новой игрой из тестового справочника.
        # Метки expected не включаются ни в описание товара, ни в ответ инструмента.
        for l in labels:
            code="TEST"+l["id"][-3:]
            title="Учебный товар "+code
            extended["registry"][code]=title
            extended["rows"].append(dict(id=l["id"],game=code,platform=l["platform"],
               title=title if l["title_matches"]=="1" else "Другое название",
               kind=l["kind"],text=l["description"],review=""))
        assert len(set(r["id"] for r in extended["rows"]))==len(extended["rows"])==32
        (path/"fixtures.json").write_text(json.dumps(extended,ensure_ascii=False),encoding="utf-8")
        sys.path.insert(0,temp)
        from harness import run,decide,ROWS
        from compare import classic,EXPECTED
        for group,expected in [("stage2",EXPECTED),("extra",{r["id"]:r["expected"] for r in labels})]:
            rows=[]
            for ident,truth in expected.items():
                calls=[]
                def policy(state):
                    calls.append(True)
                    return decide(state)
                before=time.perf_counter()
                answer,log=run(ident,policy=policy)
                ms=round(1000*(time.perf_counter()-before),2)
                draft=any(v["step"]=="draft.prepare" and v["status"]=="ok" for v in log)
                assert draft or (ident=="VG-105" and not calls and answer["reason"]=="unsafe"), (ident,log)
                rows.append(dict(id=ident,expected=truth,action=answer["action"],rules=classic(ROWS[ident]),
                               reason=answer["reason"],origin="agent" if draft else "guard",
                               policy_steps=len(calls),tool_calls=sum(e["status"]=="ok" for e in log),
                               elapsed_ms=ms,events=log))
            proposals=[r for r in rows if r["origin"]=="agent"]
            result[group]={"pipeline":metrics(rows),"proposals":metrics(proposals),
                           "tool_calls":sum(r["tool_calls"] for r in rows),"rows":rows}
    old=json.loads((ST2/"Проверка"/"AV-20.json").read_text(encoding="utf-8"))
    for new,reference in zip(result["stage2"]["rows"],old["rows"],strict=True):
        assert new["id"]==reference["id"] and new["action"]==reference["agent"]
    dest.parent.mkdir(parents=True,exist_ok=True)
    with dest.open("x",encoding="utf-8") as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print("AV-20",result["stage2"]["proposals"])
    print("Дополнительные строки",result["extra"]["proposals"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("json",type=Path)
    check(p.parse_args().json)
