"""Сохранить журнал новой учебной очереди и протокол тестов в новый каталог."""
import argparse
from datetime import datetime,timezone
import csv
from pathlib import Path
import subprocess
import sys
from store import Store, HERE


def export(out):
    audit=out/"tool-calls.csv"
    tests=out/"tests.txt"
    if tests.exists() or audit.exists():
        raise SystemExit("Выберите каталог без предыдущего протокола")
    result=subprocess.run([sys.executable,"-B","-m","unittest","discover","-v"],
                          cwd=HERE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    if result.returncode:
        sys.exit(result.stdout)
    s=Store()
    try:
        s.queue()
        trace=s.db.execute("SELECT * FROM audit ORDER BY seq").fetchall()
        assert not any(e["actor"]=="admin" for e in trace)
        assert sum(e["status"]=="ok" for e in trace)==19
        assert sum(e["status"]=="denied" for e in trace)==1
        assert sum(e["step"]=="proposal" for e in trace)==8
        out.mkdir(parents=True,exist_ok=True)
        with audit.open("x",encoding="utf-8-sig",newline="") as stream:
            writer=csv.writer(stream,delimiter=";",lineterminator="\n")
            writer.writerow(trace[0].keys())
            writer.writerows(map(tuple,trace))
        with tests.open("x",encoding="utf-8") as stream:
            stream.write("Вариант 20. Изолированные тестовые сценарии.\n")
            stream.write("Дата прогона в UTC — "+datetime.now(timezone.utc).isoformat()+"\n")
            stream.write("Python "+sys.version.split()[0]+"\n")
            stream.write("python3 -B -m unittest discover -v\n\n")
            stream.write(result.stdout)
    finally:
        s.db.close()
    print(result.stdout.splitlines()[-3:])
    print("В журнале",len(trace),"событий. Решения администратора отсутствуют.")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path)
    export(parser.parse_args().folder)
