"""Независимая проверка варианта 20 без записи в исходные файлы первых этапов."""
import csv
import gzip
import hashlib
import json
import math
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[3]
P1,P2,P3=(ROOT/f"Stage {n}" for n in (1,2,3))
PROTO=P2/"Прототип"
TEST=P3/"Проверка"
DEST=ROOT/"Защита"/"Проверка"
SOURCE="ad0c65d"

def read(f):
    return json.loads(f.read_text(encoding="utf8"))

def table(f):
    with f.open(encoding="utf-8-sig") as fp:
        return list(csv.DictReader(fp,delimiter=";"))

def chains():
    first=table(P1/"SDD"/"Таблицы"/"traceability.csv")
    second=table(P2/"Проверка"/"traceability.csv")
    ac=table(P1/"SDD"/"Таблицы"/"acceptance.csv")
    tasks=(P1/"SDD"/"tasks.md").read_text().splitlines()
    assert len(first)==len(second)==len(ac)==15
    tests=(PROTO/"test_stage2.py").read_text()
    assert len({t["Шаблон"] for t in ac})==5
    for i,(a,b,c) in enumerate(zip(first,second,ac),1):
        assert all(b[k]==v for k,v in a.items())
        assert a["EARS"]==c["EARS"]==f"E{i:02d}" and c["Код"]==a["Критерий"]==f"AC{i:02d}"
        assert any(a["Задача"]+"." in t and f"E{i:02d} / AC{i:02d}" in t for t in tasks)
        for name in b['Проверки'].split(', '):assert f'def {name}(' in tests
        for action in a['Действия UML'].split(' / '):
            d,*labels=action.split()
            diagram=(P1/"Диаграммы"/"Исходники"/(d+".puml")).read_text()
            for label in labels:assert ":"+label+" " in diagram,(i,label)
    gates=read(P1/"SDD"/"review"/"gates.json")
    return dict(links=len(first),patterns=len({t["Шаблон"] for t in ac}),
                gates={g:p["status"] for g,p in gates.items()})

def scenarios(path):
    # В исходном наборе уже есть вторая платформа. Начальное состояние AC02
    # и входную строку для PS5 готовим только во временном каталоге.
    for f in [*PROTO.glob("*.py"),*PROTO.glob("*.json"),PROTO/"schema.sql"]:
        shutil.copyfile(f,path/f.name)
    source=path/"fixtures.json"
    sample=read(source)
    record=next(row for row in sample["rows"] if row["id"]=="VG-107")
    assert record['game']=='LUMA'
    record.update(platform="PS5",text="Video game adventure. Explore the island in a single player campaign.")
    source.write_text(json.dumps(sample,ensure_ascii=False))
    sys.path.insert(0,str(path))
    from store import Store
    s=Store()
    db=s.db
    data={}
    with db:
        db.execute("DELETE FROM editions WHERE code='LUMA-PS5'")
    def editions():
        return [dict(r) for r in db.execute("SELECT * FROM editions WHERE game='LUMA' ORDER BY code")]
    before=editions()
    assert len(before)==1 and before[0]['platform']=='PC'
    assert s.prepare("VG-107",0)["action"]=="accept"
    assert editions()==before
    s.decide("VG-107",1,"approve")
    assert len(editions())==2 and editions()[1]["platform"]=="PS5"
    s.edit("VG-107","Люмен. Издание года",True)
    s.edit("VG-107","Люмен. Издание года",False)
    after=editions()
    assert before[0]==after[0] and not after[1]['published']
    assert after[1]['title']=="Люмен. Издание года"
    assert not any(r['code']=="VG-107" for r in s.catalog())
    data["AC02"]={"temporary_row":record,"before":before,"after":after}
    s.prepare("VG-101",0)
    s.decide("VG-101",1,"approve")
    assert len(s.card("new","SKY")["reviews"])==1
    assert s.prepare("VG-102",0)["reason"]=="non_game"
    try:
        with db:db.execute("INSERT INTO imported_reviews VALUES('no-ed','missing','обрыв связи')")
    except sqlite3.IntegrityError as e:
        data["AC01"]={"valid_import":True,"gamepad":"non_game","orphan_db_error":str(e),
                      "orphan_interface":"Отдельной операции для импорта отзыва без издания нет."}
        assert "FOREIGN KEY" in str(e)
    else: raise AssertionError("Принят отзыв без издания")
    assert db.execute("SELECT count(*) FROM imported_reviews").fetchone()[0]==1
    db.close()
    s=Store()
    db=s.db
    def request(user,devices):
        ans=s.feed(user,devices)
        ids=[r["id"] for r in ans["items"]]
        assert len(ids)==len(set(ids))<=10
        return dict(mode=ans["reason"],games=ids)
    primary=request("alex",["PC","PS5"])
    assert primary["mode"]=="personal" and "PORT" in primary["games"]
    assert primary["games"][0]=="AZUR"
    review="Увлекательное расследование в старом порту."
    s.rate("alex","PORT-PC",5,review,"port.1")
    assert s.card("alex","PORT")["mine"]["PORT-PC"]==[5,review]
    again=request("alex",["PS5"])
    s.enabled=False
    fallback=request("alex",["PS5"])
    assert "PORT" not in again["games"]+fallback["games"]
    assert again["mode"]=="personal" and fallback["mode"]=="suspended"
    assert len(again["games"])==6 and set(again["games"])==set(fallback["games"])
    xbox=request("new",["XBOX"])
    assert xbox["mode"]=="cold" and len(xbox["games"])==8
    with patch.object(s,"history",side_effect=sqlite3.OperationalError):
        err=s.feed("new",["XBOX"])
    assert "items" not in err and err["reason"]=="history_error"
    data["AC06–AC11"]=dict(initial=primary,after_PC_rating=again,fallback=fallback,cold=xbox,history_error=err["reason"])
    db.close()
    s=Store()
    db=s.db
    with db:
        db.execute("DELETE FROM ratings")
        db.execute("UPDATE editions SET published=game IN ('TIDE','AZUR','PORT')")
    now=lambda day:patch("store.now",return_value=f"2026-12-{day:02d}T00:00:00.000000+00:00")
    with now(1):
        feed=s.feed("new",["PC"])
        assert len(feed['items'])==3
        shown=s.display("new",feed["request"])
        assert shown==s.display("new",feed["request"])
        once=s.reports("2026-12-01","2026-12-02")["shows"]
        assert len(once)==3 and all(v[1]==1 for v in once)
        s.rate("alex","TIDE-PC",1,"первая","A")
    with now(2):
        s.display("new",s.feed("new",["PC"])["request"])
        s.rate("alex","TIDE-PC",3,"исправлено","B")
        s.rate("new","TIDE-PC",5,"","C")
    with now(3):
        s.display("alex",s.feed("alex",["PC"])["request"])
        s.rate("new","TIDE-PC",1,"","D")
    monthly=s.reports("2026-12-01","2026-12-03")
    assert monthly['votes']==[['Прилив',2,4.]] and monthly['audience']==[['PC',2]]
    assert monthly["shows"]==[["Лазурь",2],["Порт туманов",2],["Прилив",2]]
    assert not any(s.reports("2026-11-20","2026-12-01").values())
    data["AC13–AC15"]=dict(after_duplicate=once,from_01_to_03_exclusive=monthly)
    db.close()
    return data

def why():
    """Прогон настоящей функции feed из app.js. Подменены DOM, сеть и часы кадра."""
    from store import Store,DATA
    s=Store()
    js=PROTO/"static"
    ui=(js/"app.js").read_text().split('api("init").then(')[0]
    art=(js/"art.js").read_text()
    mock="""
const location={hash:""}, sessionStorage={getItem:()=>""};
const document={querySelector:()=>({}),querySelectorAll:()=>[],hidden:false};
const requestAnimationFrame=fn=>fn(0);
"""
    collect="""
(async function(){
const payload=JSON.parse(require("fs").readFileSync(0,"utf8"));
config=payload.configuration;
const out=[];
for(const response of payload.answers){
  api=async (op)=>op==="feed"?response:{};
  await feed(ticket);
  out.push(main.innerHTML);
}
process.stdout.write(JSON.stringify(out));
})().catch(e=>{console.error(e);process.exitCode=1});
"""
    answers=[]
    for user in ["alex","new"]:
        for devices in [["PC"],["PC","XBOX"],["PC","PS5"],["XBOX","PS5"],["PC","PS5","XBOX"]]:
            r=s.feed(user,devices)
            why=s.db.execute("SELECT reason FROM requests WHERE code=?",(r["request"],)).fetchone()[0]
            assert r["reason"]==why==("personal" if user=="alex" else "cold")
            assert len(r['items'])==10 and "peer" not in json.dumps(r)
            answers.append(r)
    s.db.close()
    doc=dict(configuration={"platforms":DATA["platforms"]},answers=answers)
    result=subprocess.run(["node","-e",mock+art+"\n"+ui+collect],text=True,input=json.dumps(doc),
                          capture_output=True,check=True,timeout=15)
    html=json.loads(result.stdout)
    counts={"personal":0,"cold":0}
    for req,sheet in zip(answers,html,strict=True):
        label="Похожие вкусы" if req["reason"]=="personal" else "По популярности"
        assert sheet.count(label)==10 and "peer" not in sheet
        assert all(sheet.count('data-game="'+r['id']+'"')==1 for r in req['items'])
        counts[req['reason']]+=10
    return counts

def finance():
    # Расчёт в рублях из исходных ставок без использования модели книги.
    flow=table(P3/"Расчёты"/"Потоки.csv")
    def cash(init,wait,base,admin,fixed):
        return [-init]+[0 if i<=wait else
             (base-admin)*(.5 if i<=wait+2 else 1)-fixed-(60000 if i==36 else 0)
             for i in range(1,37)]
    def pv(v):
        return sum(x/(1.15**(m/12)) for m,x in enumerate(v))
    def recover(v):
        return next((k for k in range(37) if all(sum(v[:n+1])>=0 for n in range(k,37))),None)
    catalog=1800*1200/60
    old=catalog*6+12*4*1200
    def two(p,paid_reports=True):
        return cash(2072000,3,old if paid_reports else catalog*6,catalog*(1.5+p*4)+12*.5*1200,74000)
    scenarios=[cash(2220000,4,old,catalog*(3+.1*4)+12*.5*1200,63000),two(.25)]
    outcome={}
    for sc,series in enumerate(scenarios,1):
        subset=[line for line in flow if line['Вариант']==f"С{sc}"]
        for i,(entry,value) in enumerate(zip(subset,series,strict=True)):
            assert int(entry['Месяц'])==i
            assert abs(float(entry['Поток'].replace(',','.'))*1000-value)<.001
        outcome[f'С{sc}']=dict(npv_rub=round(pv(series),2),net_rub=int(sum(series)),
                                 payback=recover(series),discounted=recover([v/1.15**(i/12) for i,v in enumerate(series)]))
    assert round(pv(two(.5))/1000,1)==-498.1
    limit=pv(two(0))/(pv(two(0))-pv(two(1)))
    assert abs(pv(two(limit)))<.001
    outcome.update(review_limit=round(limit,6),npv_at_50_rub=round(pv(two(.5)),2),
                   npv_without_old_reports=round(pv(two(.25,False)),2))
    return outcome

def agents():
    with TemporaryDirectory() as temp:
        target=Path(temp)/"rerun.json"
        subprocess.run([sys.executable,"-B",str(TEST/"agent_check.py"),str(target)],check=True,
                       stdout=subprocess.DEVNULL,timeout=100)
        trial=read(target)
    old=read(TEST/"decisions.json")
    for group in ("stage2","extra"):
        assert all(trial[group][key]==old[group][key] for key in ["pipeline","proposals","tool_calls"])
        for q,ref in zip(trial[group]["rows"],old[group]["rows"],strict=True):
            assert all(q[k]==ref[k] for k in ["id","action","origin","expected","rules","reason","policy_steps"])
    return {k:{"tools":trial[k]["tool_calls"],"proposals":trial[k]["proposals"]} for k in ["stage2","extra"]}

def load_summary(folder):
    n=read(folder/"N01.json")
    assert (n['rate_per_sec'],n['window_sec'],n['games'],n['ratings'],n['deadline_ms'])==(20,900,10000,100000,1000)
    for name,expected in n['sha256'].items():
        f=folder/name if name.endswith(".gz") else PROTO/name
        assert hashlib.sha256(f.read_bytes()).hexdigest()==expected
    with gzip.open(folder/"requests.csv.gz","rt") as fp:
        lines=list(csv.DictReader(fp))
    s=n["total"]
    assert len(lines)==s["offered"]==18000
    assert all(int(r['slot'])==i for i,r in enumerate(lines))
    answered=[v for v in lines if v["mode"]!="expired"]
    assert len(answered)==s["started"] and len(lines)-len(answered)==s["expired"]
    assert all(int(row["correct"])==1 for row in answered)
    assert sum(float(t["total_ms"])<=1000 for t in answered)==s["success_1s"]
    assert s["late_correct"]==len(answered)-s["success_1s"]
    assert sorted(float(t["total_ms"]) for t in answered)[math.ceil(.95*len(answered))-1]==s['p95_ms']
    for key in ["success_1s","correct","late_correct","expired","started","offered"]:
        assert s[key]==sum(int(t[key]) for t in table(folder/"minutes.csv"))
    return dict(utc=n['start_utc'],**s)

def main():
    with TemporaryDirectory() as temp:
        findings=dict(snapshot=SOURCE,chains=chains(),cases=scenarios(Path(temp)),
                      N05=why(),finance=finance(),agents=agents())
        print(json.dumps(findings,ensure_ascii=False,indent=1))
        if "--save" in sys.argv:
            findings.update(first=load_summary(TEST/"Нагрузка"),repeat=load_summary(DEST/"Нагрузка"))
            target=DEST/"Сверка.json"
            serialized=json.dumps(findings,ensure_ascii=False,indent=2)+"\n"
            if target.exists():assert target.read_text()==serialized
            else:target.write_text(serialized)
            print("Сводка проверена",target)
if __name__=="__main__":main()
