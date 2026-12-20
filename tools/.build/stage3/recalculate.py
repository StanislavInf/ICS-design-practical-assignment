"""Независимая проверка формул этой книги. Поддерживаются только используемые операции."""
from model import *
from functools import lru_cache
import ast
import operator
import openpyxl
from openpyxl.formula.tokenizer import Tokenizer
from openpyxl.utils.cell import range_boundaries,get_column_letter
from zipfile import ZipFile

OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,
     ast.Pow:operator.pow,ast.USub:operator.neg,ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.Lt:operator.lt,
     ast.Gt:operator.gt,ast.LtE:operator.le,ast.GtE:operator.ge}
FUN={"SUM":sum,"MAX":max,"COUNTA":lambda a:sum(v is not None for v in a),
     "AND":lambda *args:all(args),"ROUNDUP":lambda n,d:math.ceil(n*10**d)/10**d,
     "COUNTIF":lambda a,v:a.count(v)}

def parse(s):
    parts=[]
    for tk in Tokenizer(s).items:
        if tk.type=="OPERAND" and tk.subtype=="RANGE":parts.append("ref("+repr(tk.value)+")")
        else:parts.append({"=":"==","<>":"!=","^":"**"}.get(tk.value,tk.value))
    return ast.parse("".join(parts),mode="eval").body

def calc(cells,expressions,edits=None):
    @lru_cache(None)
    def value(sheet,key):
        if edits and (sheet,key) in edits:return edits[sheet,key]
        def evaluate(expr):
            def sub(a):return evaluate(a)
            if isinstance(expr,ast.BinOp):return OPS[type(expr.op)](sub(expr.left),sub(expr.right))
            if isinstance(expr,ast.UnaryOp):return OPS[type(expr.op)](sub(expr.operand))
            if isinstance(expr,ast.Constant):return expr.value
            if isinstance(expr,ast.Compare):return OPS[type(expr.ops[0])](sub(expr.left),sub(expr.comparators[0]))
            if isinstance(expr,ast.Call):
                fn=expr.func.id
                if fn=="ref":
                    ident=sub(expr.args[0]).replace("$","")
                    tab=sheet
                    if "!" in ident:
                        tab,ident=ident.split("!")
                        tab=tab.strip("'")
                    if ":" not in ident:return value(tab,ident)
                    l,t,r,b=range_boundaries(ident)
                    return [value(tab,get_column_letter(c)+str(j)) for j in range(t,b+1) for c in range(l,r+1)]
                if fn=="IF":return sub(expr.args[1] if sub(expr.args[0]) else expr.args[2])
                return FUN[fn](*(sub(x) for x in expr.args))
            raise ValueError(expr)
        if (sheet,key) in expressions:return evaluate(expressions[sheet,key])
        return cells[sheet,key]
    return value

def load(data):
    b=openpyxl.load_workbook(XLSX,read_only=True,data_only=data)
    try:
        assert b.sheetnames==["Решение","Ввод","Смета","Сценарии","Потоки","По годам","Порог","Агент"]
        return {(s.title,c.coordinate):c.value for s in b for row in s for c in row if c.value is not None}
    finally:b.close()

def same(x,y):
    if isinstance(x,(float,int)) and isinstance(y,(float,int)):return math.isclose(x,y,abs_tol=1e-7,rel_tol=1e-11)
    return x==y

def verify_workbook():
    with ZipFile(XLSX) as z:
        assert not z.testzip()
        assert "xl/charts/chart1.xml" in z.namelist()
    cells=load(False)
    cached=load(True)
    formulas={k:parse(v) for k,v in cells.items() if isinstance(v,str) and v.startswith("=")}
    read=calc(cells,formulas)
    wrong=[]
    for k in formulas:
        x,y=read(*k),cached[k]
        if not same(x,y): wrong.append((k,x,y,cells[k]))
    assert not wrong,(len(wrong),wrong[:10])
    print(f"Сверены вычисление и сохранённые значения всех формул Excel ({len(formulas)}).")
    for change in [dict(volume=1260),dict(review2=.5),dict(paid=0),dict(discount=.12),
                   dict(volume=1700,extra=5,review2=.35,sets=16),dict(pilot=0),
                   dict(requests=800000,allocation=.4),dict(exit=200),dict(discount=0)]:
        edits={("Ввод",f"B{n}"):change[k] for n,(_,k,*_) in enumerate(INPUTS,6) if k in change}
        read=calc(cells,formulas,edits)
        for s in (1,2):
            expect=compute(s,params=change)
            tests=[("Решение","F",expect["npv"]),("Решение","C",expect["total"]["tco"]),
                   ("Решение","G",expect["roi"]),("Решение","H",expect["payback"] or ">36"),
                   ("Решение","I",expect["dpay"] or ">36"),("Сценарии","K",expect["unit"]),("Сценарии","L",expect["feed"])]
            for name,letter,want in tests:
                got=read(name,letter+str(6+s))
                assert same(got,want),(name,letter,change,got,want)
    print("Девять проверок при изменённых данных на обоих сценариях пройдены.")
    return len(formulas)

if __name__=="__main__":verify_workbook()
