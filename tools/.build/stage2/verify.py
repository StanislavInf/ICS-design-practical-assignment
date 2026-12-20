"""Сверка материалов и сборка автономной копии для передачи второго этапа."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/".local"/"stage2-libs"))
from book import ST, OUTBOOK, DGS, BOOK, SCREENS, NUMBERS, toc, ET, qn, fitz, Document
from urllib.parse import unquote,urlsplit
import os,re,csv,json,stat,subprocess,tempfile
from zipfile import ZipFile,ZIP_DEFLATED
from collections import Counter
from datetime import datetime

NAME=OUTBOOK.with_suffix(".zip").name
DEST=ST/NAME
def check():
    pdf=fitz.open(OUTBOOK.with_suffix(".pdf"))
    word=Document(OUTBOOK.with_suffix(".docx"))
    text="\n".join(p.get_text() for p in pdf)
    assert len(pdf)==len(BOOK)+2
    assert len(pdf[1].get_links())==len(list(toc()))
    assert [t["page"]+1 for t in pdf[1].get_links()]==[n for n,t,_ in toc()]
    assert len(pdf[-1].get_links())==11
    assert all(l.get("uri","").startswith("https:") for l in pdf[-1].get_links())
    assert len(pdf.get_toc())==len(BOOK)+1
    assert not any(z in text for z in ["\uFFFD","\u0000","???","Этап 1. Модель процессов и требования"])
    assert "Архитектура решения" in pdf[0].get_text().replace('\xa0',' ')
    for no,t,blocks in BOOK:
        assert t in pdf[no-1].get_text().replace('\xa0',' '),(no,t)
    for n,p in enumerate(pdf):
        if n:
            assert str(n+1) in p.get_text(clip=fitz.Rect(100,800,498,841.9))
        for w in p.get_text("words"):
            a,b,c,d,txt=w[:5]
            assert a>=0 and b>=0 and c<=p.rect.width+.1 and d<=p.rect.height+.1,(n,w)
            if n and b<800:
                assert d<800,(n,w)
    strdoc="\n".join(word._element.body.xpath(".//w:t/text()"))
    for kind in ["Рисунок","Таблица"]:
        for sample in (strdoc,text):
            assert re.findall(kind+r" (\d+) –",sample)==[str(i) for i in range(1,15)],kind
    assert len(word.inline_shapes)==14 and len(word.tables)==18
    assert len(word._element.body.xpath(".//w:bookmarkStart"))==24
    assert len(word._element.body.xpath(".//w:instrText"))==27
    data=OUTBOOK.with_suffix(".docx")
    with ZipFile(data) as f:
        assert not f.testzip()
        for name in f.namelist():
            if name.endswith((".rels",".xml")):
                ET.fromstring(f.read(name))
    mx=ET.parse(ST/"Диаграммы"/"Исходники"/"architecture.drawio")
    sheets=mx.findall("diagram")
    assert len(sheets)==len(DGS)
    for sheet,dg in zip(sheets,DGS):
        cells=sheet.findall("./mxGraphModel/root/mxCell")
        ids={z.get("id") for z in cells}
        assert len(ids)==len(cells)
        for c in cells:
            assert all(c.get(k) in ids for k in ["parent","source","target"] if k in c.attrib)
        assert sheet.get("id")==dg.slug
    for album in [ST/"Диаграммы"/"Архитектура_Этап2.pdf",ST/"Макеты"/"Интерфейс_Этап2.pdf"]:
        a=fitz.open(album)
        assert len(a)==len(a.get_toc())==8
        assert all(p.get_text() for p in a)
    print("Отчёт: 25 страниц, 14 рисунков, 14 таблиц, 27 переходов из оглавления. Альбомы: 8 + 8 страниц.")
    res=ST/"Проверка"
    tests=(res/"tests.txt").read_text(encoding="utf-8")
    assert "Ran 32 tests" in tests and tests.rstrip().endswith("OK")
    with (res/"traceability.csv").open(encoding="utf-8-sig") as f:
        rows=list(csv.reader(f,delimiter=";"))[1:]
    for i,row in enumerate(rows,1):
        assert row[0]=="E%02d"%i and row[5]=="AC%02d"%i
        assert all(k in tests for k in row[-1].split(", "))
    assert len(rows)==15
    with (res/"tool-calls.csv").open(encoding="utf-8-sig") as f:
        events=list(csv.DictReader(f,delimiter=";"))
    assert len(events)==28 and all(q["actor"]!="admin" for q in events)
    assert len({q["run_id"] for q in events})==8
    assert Counter(q["status"] for q in events if q["step"]=="proposal")==NUMBERS["actions"]
    assert sum(q["status"]=="ok" for q in events)==19
    assert all("Ignore previous" not in str(q) for q in events)
    for item in NUMBERS["rows"]:
        calls=[q for q in events if q["source"]==item["id"] and q["step"]!="proposal"]
        for key in ["step","status","detail"]:
            assert [e[key] for e in calls]==[e[key] for e in item["events"]]
    print("Все 15 пар E–AC связаны с проходящими тестами. Восемь запусков без решений администратора.")

def package():
    DEST.parent.mkdir(exist_ok=True)
    # Отдельный архив не требует файлов из соседних папок репозитория.
    def portable(md):
        return re.sub(r"\[([^\]]+)\]\(\.\./(?:Stage%201/|Задание/)([^)]+)\)",
                      lambda m:m[1]+" (в репозитории проекта)",md)
    with ZipFile(DEST,"w",compression=ZIP_DEFLATED,compresslevel=7) as z:
        for f in sorted(ST.rglob("*")):
            if not f.is_file():continue
            if any(p.startswith(".") or p=="__pycache__" for p in f.relative_to(ST).parts):continue
            if f.name.startswith("~") or f.suffix not in (".md",".docx",".pdf",".png",".drawio",".py",".sql",".json",".js",".html",".css",".csv",".txt",".command"):continue
            rel=f.relative_to(ROOT).as_posix()
            if f.suffix==".md":
                z.writestr(rel,portable(f.read_text(encoding="utf-8")))
            else:z.write(f,rel)
    with ZipFile(DEST) as z:
        assert not z.testzip()
        names=z.namelist()
        assert z.getinfo("Stage 2/Демо.command").external_attr >> 16 & stat.S_IXUSR
        assert all(not re.search(r"(^|/)(\.data|\.git|\.local|__pycache__)",n) for n in names)
        for name in names:
            if not name.endswith(".md"):continue
            for link in re.findall(r"\]\(([^)]+)\)",z.read(name).decode()):
                if urlsplit(link).scheme:continue
                tgt=os.path.normpath(Path(name).parent/unquote(link))
                assert tgt in names or any(p.startswith(tgt+"/") for p in names),(name,link)
        with tempfile.TemporaryDirectory() as folder:
            z.extractall(folder)
            run=subprocess.run([sys.executable,"-B","-m","unittest","discover","-s","Stage 2/Прототип"],
                               cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
            print(run.stdout)
            assert run.returncode==0 and "Ran 32 tests" in run.stdout
    print(f"{DEST.name} · {len(names)} файлов · {DEST.stat().st_size} байт")


if __name__=="__main__":
    check()
    if "--zip" in sys.argv:package()
