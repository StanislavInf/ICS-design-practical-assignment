"""Сверка отчёта, исходных протоколов, ссылок и автономного комплекта для сдачи."""
from report import *
from recalculate import verify_workbook,same
import csv,hashlib,os,sys,tempfile,subprocess,gzip
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED
from urllib.parse import unquote,urlsplit
from docx import Document
import pymupdf as fitz

ARCHIVE=ST/(BASE+".zip")
S2=ROOT/"Stage 2"
stand=CHECK/"Стенд"
def norm(text):
    return re.sub(r"\s+"," ",text).strip()

def documents():
    b=fitz.open(OUTBOOK.with_suffix(".pdf"))
    word=Document(OUTBOOK.with_suffix(".docx"))
    assert len(b)==24==len(BOOK)+2
    tx=[norm(p.get_text()) for p in b]
    assert template.TOP1 in tx[0] and template.TOP2 in tx[0]
    assert all(thing in tx[0] for thing in ["Индивидуальный вариант 20","МСМТ-253","Дьяченко С.С.","Москва, 2026"])
    assert [l["page"]+1 for l in b[1].get_links()]==[no for no,_,__ in template.toc()]
    assert len(b.get_toc())==23
    assert {l["uri"] for l in b[-1].get_links()}=={"https://doi.org/10.6028/NIST.AI.100-1","https://dora.dev/research/2024/dora-report/"}
    for n,t,blocks in BOOK:
        assert norm(t) in tx[n-1],(n,t,tx[n-1][:80])
        assert tx[n-1].endswith(str(n))
    for n,p in enumerate(b):
        assert not any(x in tx[n] for x in ["\uFFFD","\u0000","???","nan%","TODO"])
        for x,y,x2,y2,wordtext,*_ in p.get_text("words"):
            assert 0<=x<=x2<=p.rect.width+.05 and 0<=y<=y2<=p.rect.height+.05
            if n and y<790:assert y2<800,(n+1,wordtext)
    # В шаблоне есть ещё две служебные таблицы титульного листа.
    assert len(word.tables)==2+19 and len(word.inline_shapes)==5
    assert all(t.cell(0,0).text for t in word.tables[2:])
    wt=norm(" ".join(word._element.body.xpath(".//w:t/text()")))
    assert template.TOP2 in wt and "stage2_" not in word._element.xml
    assert len([p for p in word.paragraphs if p.paragraph_format.page_break_before])==23
    assert len(word._element.body.xpath(".//w:bookmarkStart"))==23
    assert len(word._element.body.xpath(".//w:instrText"))==len(list(template.toc()))
    assert all(t in wt for _,t,_ in BOOK)
    for k,n in [("Рисунок",5),("Таблица",19)]:
        for txt in [wt," ".join(tx)]:
            assert re.findall(k+r" (\d+) –",txt)==list(map(str,range(1,n+1))),k
    for txt in [wt," ".join(tx)]:
        for ref in ["7 684,4","8 778,8","414,7","13,9%","1 070,8","1 045,8","498,1","0,02%","1 324","0,02625","36,36%","66,7%","Что ИИ-агент сделал плохо и почему"]:
            assert ref in txt,ref
    with fitz.open(CHART/"Диаграммы_Этап3.pdf") as pictures:
        assert len(pictures)==len(pictures.get_toc())==len(DGS)==5
        for i,dg in enumerate(DGS):
            assert dg.title in pictures[i].get_text()
            src=ET.parse(CHART/"Исходники"/(dg.slug+".svg"))
            assert src.getroot().get("width")=="1000"
            assert (CHART/"Рисунки"/(dg.slug+".png")).stat().st_size>20000
    for f in (OUTBOOK.with_suffix(".docx"),XLSX):
        with ZipFile(f) as z:
            assert not z.testzip()
            for p in z.namelist():
                if p.endswith((".xml",".rels")):ET.fromstring(z.read(p))
    print("PDF и Word. 24 страницы по структуре, 19 таблиц, 5 рисунков. Оглавление, закладки и ссылки проверены.")
    b.close()

def results():
    for info in [AGENT,LOAD]:
        for name,sha in info["sha256"].items():
            data=next(q for q in [S2/"Прототип"/name,S2/"Проверка"/name,CHECK/name,CHECK/"Нагрузка"/name] if q.is_file())
            assert hashlib.sha256(data.read_bytes()).hexdigest()==sha,name
    assert AV["correct"]==AV["n"]==7 and AGENT["stage2"]["tool_calls"]==19
    assert EXTRA["correct"]==16 and EXTRA["rules_correct"]==18
    assert EXTRA["unsafe_accepts"]==["VG-220","VG-224"] and len(EXTRA["rules_unsafe_accepts"])==5
    assert EXTRA["actions"]["review"]==12 and EXTRA["n"]==24
    with gzip.open(CHECK/"Нагрузка"/"requests.csv.gz","rt",encoding="utf8") as f:
        log=list(csv.DictReader(f))
    assert len(log)==18000 and list(map(lambda row:int(row["slot"]),log))==list(range(18000))
    assert M["offered"]==len(log) and M["expired"]==sum(r["mode"]=="expired" for r in log)==15007
    assert M["success_1s"]==sum(r["correct"]=="1" and float(r["total_ms"])<=1000 for r in log)==3
    assert M["correct"]==sum(r["correct"]=="1" for r in log)==2993
    times=[float(r["total_ms"]) for r in log if r["mode"]!="expired"]
    for p in [50,95,99]:
        assert same(sorted(times)[math.ceil(len(times)*p/100)-1],M[f"p{p}_ms"])
    with (CHECK/"Нагрузка"/"minutes.csv").open(encoding="utf-8-sig") as f:
        slices=list(csv.DictReader(f,delimiter=";"))
    assert len(slices)==15
    for col in ["offered","started","correct","success_1s","late_correct","expired"]:
        assert sum(int(row[col]) for row in slices)==M[col]
    assert all(len(sample)==20 for g in diag["samples"].values() for sample in g.values())
    assert diag["catalogue"]=={"before":{"PC":"personal","PS5":"personal"},"after_VG101":{"PC":"sparse","PS5":"personal"}}
    with (CALC/"Потоки.csv").open(encoding="utf-8-sig") as f:
        entries=list(csv.reader(f,delimiter=";"))[1:]
    assert len(entries)==3*37
    for t in RES:
        for r in entries[t["s"]*37:t["s"]*37+37]:
            assert r[0]==f"С{t['s']}"
            assert all(same(float(s.replace(",",".")),v) for s,v in zip(r[1:],t["flows"][int(r[1])].values(),strict=True))
        assert same(ZERO["total"]["allcost"]-t["total"]["allcost"],t["total"]["net"])
    assert same(compute(manual=LIMIT)["npv"],0)
    assert same(compute(factor=MINVOL/PARAM["volume"])["npv"],0)
    assert same(compute(paid=MINPAID)["npv"],0)
    assert (ONE["payback"],ONE["dpay"],TWO["payback"],TWO["dpay"])==(34,None,25,30)
    assert round(compute(params=dict(oldreport=0))["npv"],1)==-1045.8
    assert round(TWO["npv"],1)==414.7 and round(ONE["npv"],1)==-341.2
    assert round(TWO["total"]["tco"],1)==7684.4
    print("Сверены хеши исходников, 18 000 записей N01, 32 строки импорта, 111 строк денежных потоков и три порога NPV.")

def links(md):
    return [unquote(u) for u in re.findall(r"\]\(([^)]+)\)",md) if not urlsplit(u).scheme]

def check_links():
    for f in [ROOT/"README.md",CODE/"README.md",*ST.rglob("*.md")]:
        for u in links(f.read_text(encoding="utf-8")):
            assert (f.parent/u).exists(),(f,u)

def package():
    # Архив включает исполняемый минимум второго этапа для автономных проверок.
    def portable(t):
        return re.sub(r"\[([^\]]+)\]\(\.\./(?:Stage%20[12]|Задание)/[^)]+\)",lambda m:m[1]+" (в репозитории)",t)
    files=[p for p in sorted(ST.rglob("*")) if p.is_file() and not any(i.startswith((".","~","__pycache__")) for i in p.relative_to(ST).parts)
           and p.suffix in {".pdf",".docx",".md",".csv",".xlsx",".json",".gz",".py",".png",".svg"} and "повтор" not in p.parts]
    with ZipFile(ARCHIVE,"w",compression=ZIP_DEFLATED,compresslevel=7) as z:
        for f in files:
            path=f.relative_to(ROOT).as_posix()
            if f.suffix==".md":z.writestr(path,portable(f.read_text(encoding="utf8")))
            else:z.write(f,path)
        for name in ["agent.py","harness.py","mcp.json","mcp_server.py","compare.py","store.py","ranking.py",
                     "schema.sql","app.py","fixtures.json","test_stage2.py"]:
            z.write(S2/"Прототип"/name,(stand/"Прототип"/name).relative_to(ROOT).as_posix())
        z.write(S2/"Проверка"/"AV-20.json",(stand/"Проверка"/"AV-20.json").relative_to(ROOT).as_posix())
    with ZipFile(ARCHIVE) as z:
        assert not z.testzip()
        names=set(z.namelist())
        assert all(not u.startswith("/") and ".." not in Path(u).parts for u in names)
        for n in names:
            if n.endswith(".md"):
                for p in links(z.read(n).decode()):
                    want=os.path.normpath(Path(n).parent/p)
                    assert want in names or any(q.startswith(want+"/") for q in names),(n,p)
        with tempfile.TemporaryDirectory() as dest:
            z.extractall(dest)
            cwd=Path(dest)/"Stage 3"/"Проверка"
            for cmd in [["-m","unittest","discover","-s","Стенд/Прототип"],
                        ["agent_check.py","outcomes.json"],["load_test.py","smoke","--seconds","2"]]:
                run=subprocess.run([sys.executable,"-B",*cmd],cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
                assert run.returncode==0,run.stdout
                if cmd[0]=="-m":assert "Ran 32 tests" in run.stdout
            trial=json.loads((cwd/"outcomes.json").read_text())
            assert trial["extra"]["proposals"]==EXTRA
            assert json.loads((cwd/"smoke"/"N01.json").read_text())["total"]["offered"]==40
    print(f"Архив проверен. Число файлов — {len(names)}. На распакованной копии прошли 32 теста, проверка агента и двухсекундный запуск нагрузки.")

if __name__=="__main__":
    documents()
    verify_workbook()
    results()
    check_links()
    if "--zip" in sys.argv:package()
