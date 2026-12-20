"""Открытая нагрузка на локальный обработчик feed. Вся база находится в памяти."""
import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import platform
import queue
import sqlite3
import sys
import threading
import time

HERE=Path(__file__).resolve().parent
PROTO=(HERE/"Стенд" if (HERE/"Стенд").is_dir() else HERE.parents[1]/"Stage 2")/"Прототип"
sys.path.insert(0,str(PROTO))
from app import api
from store import Store, connect, Snapshot

RATE=20
DEADLINE=1.0
N=10_000
WARM=10

def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")

def game(n):
    return f"G{n:05d}"

def prepare():
    s=Store()
    s.db.close()
    s.db=db=connect(":memory:")
    with db:
        db.executemany("INSERT INTO games VALUES(?,?,?)",
                       ((game(i),game(i),"Тест") for i in range(N)))
        db.executemany("INSERT INTO editions VALUES(?,?,?,?,1)",
                       ((game(i)+"-PC",game(i),"PC",game(i)) for i in range(N)))
        # Ровно десять разных авторов на игру. Одну оценку на G00000 дал alex.
        db.executemany("INSERT INTO ratings VALUES(NULL,?,?,?,?,?,?)",
          ((f"r{j*N+i}", "alex" if (i,j)==(0,9) else f"peer{j}", game(i)+"-PC",
            5 if i%2==0 else 1, "", "2026-11-01T10:00:00.000000+00:00")
           for j in range(10) for i in range(N)))
    assert db.execute("SELECT COUNT(*) FROM games").fetchone()[0]==N
    assert db.execute("SELECT COUNT(*) FROM ratings").fetchone()[0]==10*N
    s.snapshot=Snapshot(db.execute("SELECT * FROM current_ratings WHERE player LIKE 'peer%'"))
    return s

def invoke(s,user):
    result=api(s,"feed",{"player":user,"platforms":["PC"]},False)
    mode=result["reason"]
    # У нового игрока все равны по популярности. С историей первыми идут чётные.
    personal=user=="alex"
    want=range(2,22,2) if personal else range(10)
    correct=(mode==("personal" if personal else "cold")
             and [r["id"] for r in result["items"]]==[game(j) for j in want]
             and all(r["devices"]==["PC"] for r in result["items"]))
    return mode,correct

def percentile(vals,p):
    return sorted(vals)[math.ceil(len(vals)*p)-1] if vals else None

def summarize(rows):
    done=[r for r in rows if r[2]!="expired"]
    lat=[r[4] for r in done]
    counts=Counter(r[2] for r in rows)
    return dict(offered=len(rows),started=len(done),expired=counts["expired"],
                correct=sum(r[5] for r in rows),success_1s=sum(r[6] for r in rows),
                late_correct=sum(r[5]-r[6] for r in rows),modes=dict(counts),
                p50_ms=percentile(lat,.50),p95_ms=percentile(lat,.95),p99_ms=percentile(lat,.99),
                p95_service_ms=percentile([r[4]-r[3] for r in done],.95),
                max_dispatch_ms=max(r[7] for r in rows))

def run(out,seconds):
    assert seconds>0
    out.mkdir(parents=True,exist_ok=True)
    for name in ("N01.json","requests.csv.gz","minutes.csv"):
        if (out/name).exists():raise SystemExit("Укажите другую папку для нового прогона")
    print("Подготовка учебного среза",flush=True)
    s=prepare()
    users=["new","alex"]
    for i in range(WARM):
        mode,ok=invoke(s,users[i%2])
        assert ok,mode
    # Единственная рабочая нить повторяет сериализацию SQLite в Store.feed.
    # Новый запрос приходит независимо от завершения предыдущего. Просроченный
    # до начала обслуживания слот снимается с очереди и засчитывается как отказ.
    pending=queue.Queue()
    result=[]
    clock=time.perf_counter
    def worker():
        while True:
            item=pending.get()
            if item is None:return
            i,due,sent=item
            user=users[i%2]
            began=clock()
            mode="expired"
            ok=False
            if began-due < DEADLINE:
                try: mode,ok=invoke(s,user)
                except Exception as exc: mode="error_"+type(exc).__name__
            elapsed=clock()-due
            result.append((i,user,mode,round((began-due)*1000,4),round(elapsed*1000,4),
                           int(ok),int(ok and elapsed<=DEADLINE),round((sent-due)*1000,4)))
    t=threading.Thread(target=worker)
    t.start()
    started=stamp()
    start=clock()
    print("Начало окна",started,flush=True)
    for i in range(seconds*RATE):
        due=start+i/RATE
        time.sleep(max(0,due-clock()))
        pending.put((i,due,clock()))
        if i and i%(RATE*60)==0:
            print(i//(RATE*60),"мин.",i,"слотов",len(result),"итогов",flush=True)
    pending.put(None)
    t.join()
    wall=clock()-start
    finished=stamp()
    s.db.close()
    assert [r[0] for r in result]==list(range(seconds*RATE))
    with gzip.open(out/"requests.csv.gz","xt",encoding="utf8",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["slot","profile","mode","dequeued_ms","total_ms","correct","ok_1s","dispatch_ms"])
        w.writerows(result)
    windows=[]
    for a in range(0,len(result),RATE*60):
        m=summarize(result[a:a+RATE*60])
        del m["modes"]
        windows.append({"minute":1+len(windows),**m})
    with (out/"minutes.csv").open("x",encoding="utf-8-sig",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(windows[0]),delimiter=";",lineterminator="\n")
        w.writeheader()
        w.writerows(windows)
    info={"start_utc":started,"end_utc":finished,"elapsed_with_drain_s":round(wall,3),
          "host":[platform.system(),platform.machine(),platform.python_version(),sqlite3.sqlite_version],
          "entry":"app.api(feed) / Store.feed / in-memory SQLite", "workers":1,
          "rate_per_sec":RATE,"window_sec":seconds,"deadline_ms":1000,"warmup":WARM,
          "games":N,"ratings":N*10,"strategy":"open-loop FIFO; discard at dequeue if wait >= 1 s",
          "total":summarize(result),"by_profile":{u:summarize([r for r in result if r[1]==u]) for u in users},
          "sha256":{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in
                     [PROTO/key for key in ["app.py","store.py","ranking.py","schema.sql"]]+[out/"requests.csv.gz"]}}
    (out/"N01.json").write_text(json.dumps(info,indent=2,ensure_ascii=False)+"\n",encoding="utf8")
    print(info["total"],flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--seconds",type=int,default=900)
    args=p.parse_args()
    run(args.out,args.seconds)
