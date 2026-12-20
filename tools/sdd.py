"""Локальная процедура SDD для учебного варианта 20. Python 3.10+, из корня проекта."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "tools" / ".build"
STAGE = ROOT / "Stage 1"
DIAGRAMS = STAGE / "Диаграммы"
SOURCES = DIAGRAMS / "Исходники"
S = STAGE / "SDD"
SPEC = S / "spec.md"
GATES = S / "review" / "gates.json"
PENDING = "Предварительный проект"
NAMES = {"UC", "D1", "D2", "D3", "D4"}

def read(p):
    return Path(p).read_text(encoding="utf-8")

def need(ok, why):
    if not ok:
        raise SystemExit("Проверка остановлена. " + why)

def write(p, body):
    Path(p).write_bytes(body.encode("utf-8"))

def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def sections():
    """Структура spec.md нужна для экспорта и сборки отчёта."""
    result = {}
    blocks = re.split(r"(?m)^## ", read(SPEC))[1:]
    for block in blocks:
        title, body = block.strip().split("\n", 1)
        n = int(title.split(".")[0]) if title[0].isdigit() else 0
        result[n] = (title, re.split(r"\n\s*\n", body.strip()))
    need(set(result) == set(range(11)), "Разделы спецификации")
    return result

def table(text):
    return [[z.strip() for z in row.strip("|").split("|")]
            for row in text.splitlines() if row.startswith("|") and not row.startswith("|---")]

def tables():
    return {n:[table(b) for b in items if b.startswith("|")] for n,(_,items) in sections().items()}

def csvbytes(rows):
    stream=io.StringIO()
    csv.writer(stream, delimiter=";",lineterminator="\n").writerows(rows)
    return stream.getvalue().encode("utf-8-sig")

def check_graphs():
    model=json.loads(read(BUILD / "model.json"))
    draw=ET.parse(SOURCES / "games.drawio")
    xmi=ET.parse(SOURCES / "games.xmi")
    ids=[e.get("{http://www.omg.org/spec/XMI/20131001}id") for e in xmi.iter() if e.tag!="body"]
    need(None not in ids and len(ids)==len(set(ids)), "Идентификаторы XMI")
    need(set(model)==NAMES=={s.get("id") for s in draw.findall("diagram")}, "Ожидаются UC и D1–D4")
    need(xmi.find('.//node[@behavior="D3"]') is not None, "Нет детализации A0")
    need(sum(n["type"]=="actor" for n in model["UC"]["nodes"].values())==2, "Роли UC")
    for e in xmi.iter():
        for k,v in e.attrib.items():
            if k in ("source","target","node","behavior","inPartition","association","memberEnd","type","addition","extendedCase","extensionLocation"):
                need(set(v.split())<=set(ids), "Ссылка XMI "+v)
    actions=set()
    for d,g in model.items():
        cells=draw.find(f"diagram[@id='{d}']").findall(".//mxCell")
        names={e.get("id") for e in cells}
        need(len(cells)==len(names) and set(g["nodes"])<=names, d+" узлы")
        edges=[(a,b) for a,b,_ in g["edges"]]
        need(edges==[(e.get("source"),e.get("target")) for e in cells if e.get("edge")=="1"],d+" переходы")
        need(all(a in names and b in names for a,b in edges), d+" отсутствует конец связи")
        code=read(SOURCES / (d+".puml"))
        need(code.startswith("@startuml") and code.strip().endswith("@enduml"),d+" исходник")
        if d=="UC":
            continue
        nodes={k:v["type"] for k,v in g["nodes"].items() if v["type"] not in {"label","head","band"}}
        for i,kind in nodes.items():
            need(d+"_"+i in ids,d+" узел XMI "+i)
            if kind=="decision":
                guards=[v for a,_,v in g["edges"] if a==i]
                need(len(guards)>1 and all(guards),d+" условия развилки "+i)
            if kind in ("action","green"):
                need(":"+g["nodes"][i]["label"]+";" in code,d+" действие в исходнике "+i)
                if d!="D1":
                    actions.add((d,i))
        for reverse in (False,True):
            seen={i for i,k in nodes.items() if k==("end" if reverse else "start")}
            for _ in nodes:
                for a,b in edges:
                    if reverse:
                        a,b=b,a
                    if a in seen:
                        seen.add(b)
            need(seen==set(nodes), d+" пути от начала до завершения")
    return actions

def prepare(save=False):
    t=tables()
    actions=check_graphs()
    used=set()
    e=t[7][0]
    m=t[10][0]
    stories={row[0]:set(row[2].split()) for row in t[0][0][1:]}
    processes={r[0].split(".")[0] for r in t[1][0][1:]}
    need(len(e)==len(m)==16 and len(stories)==7 and len(processes)==5, "EARS, история, матрица или процесс пропущены")
    need({r[1] for r in e[1:]}=={"Ubiquitous","Event-driven","Unwanted behaviour","State-driven","Optional"}, "Пять шаблонов EARS")
    src=" ".join(read(BUILD / "case.txt").split())
    for name in ("Ведение каталога видеоигр","Учёт пользовательских оценок","Подбор видеоигр","Просмотр рекомендаций","Отчётность","на любой платформе","Amazon Video Games"):
        need(name in src,"Проверить исходный кейс, фрагмент «"+name+"»")
    need(len(t[8][0])==7 and len(t[8][1])==6 and len(t[9][0])==5, "KPI, НФТ и проверка ИИ")
    for i,row in enumerate(t[9][1][1:],1):
        need(row[0]=="P"+str(i) and "## "+row[0]+". " in read(S / "constitution.md"),"Принцип "+row[0])
    need(len(t[9][1])==8, "Семь принципов")
    for n,(req,trace) in enumerate(zip(e[1:],m[1:]),1):
        need(len(trace)==len(req)==7 and all(req) and all(trace),"Заполнить строку "+str(n))
        eid,us,bp,loc,mod,ac,work=trace
        need(req[0]==eid==f"E{n:02d}" and req[3]==ac==f"AC{n:02d}", eid+" коды проверки")
        need(us in stories and ac in stories[us] and set(bp.split(", "))<=processes,eid+" история и процесс")
        for group in loc.split(" / "):
            d,*names=group.split()
            need(names and all((d,a) in actions for a in names),eid+" действие "+group)
            used.update((d,a) for a in names)
        need(re.fullmatch(r"W\d\d",work),eid+" код задачи")
    need(used==actions, "Неполный охват действий "+str(actions-used))
    need(all({x[5] for x in m[1:] if x[1]==s}==acs for s,acs in stories.items()), "Покрытие пользовательских историй")
    for name,rows in {"acceptance":e,"traceability":m,"stories":t[0][0],"kpi":t[8][0],"quality":t[8][1],"ai-requirements":t[9][0]}.items():
        dest=S / "Таблицы" / (name+".csv")
        if save:
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(csvbytes(rows))
        need(dest.exists() and dest.read_bytes()==csvbytes(rows), "Обновить "+name+".csv командой specify")
    return m[1:]

def approved(code):
    info=json.loads(read(GATES))[code]
    if info["status"]!="approved":
        return False
    if not all(info.values()) or not re.fullmatch("[0-9a-f]{7,40}",info["revision"]):
        return False
    proof=ROOT / info["decision_file"]
    if not proof.is_file() or not proof.stat().st_size or proof.resolve()==GATES.with_name("form.md").resolve():
        return False
    subject=S/("spec.md" if code=="G1" else "plan.md")
    data=subprocess.run(["git","show",info["revision"]+":"+subject.relative_to(ROOT).as_posix()],cwd=ROOT,capture_output=True)
    return info["subject"]==subject.name and data.returncode==0 and data.stdout==subject.read_bytes()

def phase(cmd,preview,rows):
    gate="G1" if cmd=="plan" else "G2"
    prev=SPEC if cmd=="plan" else S/"plan.md"
    need(prev.is_file(),"Сначала подготовьте "+prev.name)
    if cmd=="tasks":
        need(digest(SPEC) in read(prev),"План устарел")
    if not preview:
        need(approved("G1"),"Нужна рецензия преподавателя на рассматриваемую версию спецификации")
        if cmd=="tasks":
            need(approved("G2") and PENDING not in read(prev),"Требуется проверка плана")
    dest=S/(cmd+".md")
    if dest.exists() and preview and PENDING not in read(dest):
        need(False,"Сохраните согласованную версию отдельно до формирования нового проекта")
    if preview:
        status=PENDING+". Решение "+gate+" ожидается."
    else:
        status="Сформировано по рассмотренной версии "+prev.name+"."
    text=read(BUILD / (cmd+".template.md")).replace("{{status}}",status)
    text=text.replace("{{hash}}",digest(prev))
    # Условия завершения задач и состав плана берутся из действующей спецификации.
    by_id={a[0]:a for a in tables()[7][0][1:]}
    if cmd=="plan":
        text+="\n## Проверяемый объём\n\n| Код | Требование | Действия | Приёмка |\n|---|---|---|---|\n"
        for eid,_,_,loc,_,ac,_ in rows:
            text+=f"| {eid} | {by_id[eid][2]} | {loc} | {ac} |\n"
    else:
        for work in sorted({r[-1] for r in rows}):
            picked=[r for r in rows if r[-1]==work]
            checks=", ".join(r[0]+" / "+r[5] for r in picked)
            need("{{"+work+"}}" in text, "Нет шаблона "+work)
            text=text.replace("{{"+work+"}}",checks)
    need("{{" not in text, "Не заполнен шаблон "+cmd)
    write(dest,text)
    print(dest.relative_to(ROOT),status)

def check(rows):
    for dest,prev in [("plan.md","spec.md"),("tasks.md","plan.md")]:
        text=read(S/dest)
        need(digest(S/prev) in text,"Устарел "+dest)
        for eid,_,_,loc,_,ac,work in rows:
            prefix="| "+eid+" |" if dest=="plan.md" else "- [ ] "+work+"."
            line=next((l for l in text.splitlines() if l.replace("[x]","[ ]").startswith(prefix)),"")
            need(eid in line and ac in line and (loc in line if dest=="plan.md" else True), dest+" "+eid+" "+work)
    need(approved("G1") or PENDING in read(S/"plan.md"),"План без решения G1")
    need((approved("G1") and approved("G2")) or PENDING in read(S/"tasks.md"), "Задачи без согласований")
    print("Сверены коды пяти диаграмм, 15 требований и проверок, семи историй, семи принципов, плана и задач.")
    for gate in ("G1","G2"):
        print(gate,"есть запись о согласовании версии" if approved(gate) else "решение не подтверждено")

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("phase",choices=("specify","plan","tasks","check"))
    cli.add_argument("--preview",action="store_true")
    options=cli.parse_args()
    matrix=prepare(save=options.phase=="specify")
    if options.phase in ("plan","tasks"):
        phase(options.phase,options.preview,matrix)
    elif options.phase=="check":
        check(matrix)
    else:
        print("Спецификация и модели проверены. Таблицы обновлены.")
