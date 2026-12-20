"""Повторяемый прогон без публикации и без фиктивных решений человека."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
from time import perf_counter
from agent import predict
from harness import eligible, unsafe, run, ROWS, DATA

# Контрольные решения заданы как условия примеров. Это не разметка данных Amazon.
EXPECTED = {"VG-101":"accept", "VG-102":"exclude", "VG-103":"exclude", "VG-104":"review",
            "VG-105":"review", "VG-106":"accept", "VG-107":"accept", "VG-108":"review"}
# Отдельные диагностические фразы, не входящие в обучение или партию.
PROBES = [
    ("game","Сюжетная одиночная игра про зимнюю экспедицию."),
    ("accessory","Protective game case for a digital video game."),
    ("game","Adventure game. Single player story."),
    ("console","Portable console hardware and storage."),
    ("accessory","Wireless controller with vibration and charging cable.")
]


def classic(row):
    if unsafe(row):
        return "review"
    if row["kind"] in ("console","accessory"):
        return "exclude"
    return "accept" if eligible(row) else "review"


def collect():
    results=[]
    direct={}
    for ident,row in ROWS.items():
        direct[ident]=classic(row)
        start=perf_counter()
        answer,trace=run(ident)
        ms=round((perf_counter()-start)*1000,2)
        results.append({"id":ident,"expected":EXPECTED[ident],"rules":direct[ident],"agent":answer["action"],
                        "reason":answer["reason"],"elapsed_ms":ms,"events":trace})
    repeats=1000
    start=perf_counter()
    for _ in range(repeats):
        for row in ROWS.values():
            classic(row)
    rules_ms=(perf_counter()-start)*1000/repeats
    probes=[{"expected":label,"description":txt,"prediction":predict(txt,DATA["training"])}
            for label,txt in PROBES]
    return {
        "batch":DATA["batch"],"source":DATA["source"],"finished_utc":datetime.now(timezone.utc).isoformat(),
        "scope":"Отдельный прогон без записи в БД и без действий администратора. Проверяются проекты решений.",
        "total":len(results),"training_size":sum(map(len,DATA["training"].values())),
        "rules_matches":sum(x["expected"]==x["rules"] for x in results),
        "agent_matches":sum(x["expected"]==x["agent"] for x in results),
        "actions":dict(Counter(x["agent"] for x in results)),
        "completed_calls":sum(e["status"]=="ok" for x in results for e in x["events"]),
        "blocked":sum(e["status"]=="denied" for x in results for e in x["events"]),
        "rules_mean_batch_ms":round(rules_ms,4),"rules_repeats":repeats,
        "agent_single_batch_ms":round(sum(x["elapsed_ms"] for x in results),2),
        "timing_note":"Правила проверяют записи в памяти. Harness включает запуск изолированных процессов и stdio. Это разные затраты полных путей обработки, не тест быстродействия модели рекомендаций.",
        "rows":results,"classification_probes":probes}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,help="Новый файл для сохранения журнала")
    args=parser.parse_args()
    data=collect()
    text=json.dumps(data,ensure_ascii=False,indent=2)
    if args.out:
        with args.out.open("x",encoding="utf-8") as stream:
            stream.write(text+"\n")
        print(json.dumps({k:v for k,v in data.items() if k!="rows"},ensure_ascii=False,indent=2))
    else:
        print(text)
    if data["agent_matches"]!=len(EXPECTED):
        raise SystemExit(1)
