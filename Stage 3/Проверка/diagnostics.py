"""Парное сравнение двух способов чтения неизменной истории. Запись оценок в этом опыте отсутствует."""
from load_test import *
from statistics import median

def measure(s,name):
    t=time.perf_counter()
    mode,ok=invoke(s,name)
    assert ok
    return round((time.perf_counter()-t)*1000,4)

def run_diagnostic(out):
    if out.exists():raise SystemExit("Задайте новый файл для прогона")
    small=Store()
    def reasons():
        return {x:small.feed("alex",[x])["reason"] for x in ["PC","PS5"]}
    earlier=reasons()
    small.prepare("VG-101",0)
    small.decide("VG-101",1,"approve")
    later=reasons()
    assert earlier=={"PC":"personal","PS5":"personal"}
    assert later=={"PC":"sparse","PS5":"personal"}
    small.db.close()
    a=prepare()
    b=Store()
    b.db.close()
    b.db=connect(":memory:")
    a.db.backup(b.db)
    b.snapshot=a.snapshot
    t=time.perf_counter()
    b.db.executescript("""
    CREATE TEMP TABLE current_ratings AS SELECT * FROM main.current_ratings;
    CREATE INDEX temp.by_player ON current_ratings(player);
    CREATE INDEX temp.game_player ON current_ratings(game,player);
    """)
    prep_ms=round((time.perf_counter()-t)*1000,3)
    samples={"view":{"new":[],"alex":[]},"copy":{"new":[],"alex":[]}}
    for turn in range(-2,20):
        order=[("view",a),("copy",b)]
        for user in (["new","alex"] if turn%2==0 else ["alex","new"]):
            for kind,s in (order if turn%2==0 else order[::-1]):
                elapsed=measure(s,user)
                if turn>=0:samples[kind][user].append(elapsed)
    a.db.close()
    b.db.close()
    info={"utc":stamp(),"unit":"ms","sequential":True,"warmup_per_mode":2,
          "fixed_data_only":True,"preparation_ms":prep_ms,
          "median":{k:{user:median(vals) for user,vals in v.items()} for k,v in samples.items()},
          "mean":{k:sum(v["new"]+v["alex"])/40 for k,v in samples.items()},
          "samples":samples,"catalogue":{"before":earlier,"after_VG101":later}}
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("x",encoding="utf-8") as f:json.dump(info,f,ensure_ascii=False,indent=2)
    print(info["median"],info["mean"],info["catalogue"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("json",type=Path)
    run_diagnostic(p.parse_args().json)
