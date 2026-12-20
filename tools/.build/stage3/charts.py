"""Векторные диаграммы. Одна разметка для SVG, печатной страницы и DOCX."""
from model import *
from html import escape
import sys
sys.path.insert(0,str(ROOT/"tools"/".build"/"stage2"))
from diagrams import Canvas,HexColor,fitz,pdfmetrics,landscape,A4
INK="#15314B"
TEAL="#0B6964"
OCHRE="#A85319"
BLUE="#315E88"
PALE="#E6EFF5"
LIGHT="#F4F7FA"
GRID="#CFDCE4"
GRAY="#4C6475"
WHITE="#FFFFFF"
RED="#9D392C"
class Figure:
    def __init__(self,slug,title,desc,h):
        self.slug,self.title,self.desc,self.h=slug,title,desc,h
        self.items=[]
        self.box(0,0,1000,h,WHITE)
    def box(self,x,y,w,h,bg):
        assert x>=0 and x+w<=1000.1 and w>=0 and 0<=y<=y+h<=self.h+.1
        self.items.append(("rect",(x,y,w,h,bg)))
    def line(self,pts,color=GRID,thick=1.6):
        self.items.append(("polyline",(pts,color,thick)))
    def circle(self,x,y,r,color):
        self.items.append(("circle",(x,y,r,color)))
    def txt(self,x,y,s,size=20,col=INK,bold=False,anchor="start"):
        length=pdfmetrics.stringWidth(s,"SB" if bold else "Sans",size)
        start=x-length*{"start":0,"middle":.5,"end":1}[anchor]
        assert start>=0 and start+length<=1000.1 and size*.7<y<self.h-1,(self.slug,s,start,start+length,y)
        self.items.append(("text",(x,y,s,size,col,bold,anchor)))
    def mid(self,x,y,s,*args):self.txt(x,y,s,*args,anchor="middle")
    def right(self,x,y,s,*args):self.txt(x,y,s,*args,anchor="end")
    def paint(self,c,x,y,width):
        c.saveState()
        c.translate(x,y)
        c.scale(width/1000,width/1000)
        H=self.h
        for kind,vals in self.items:
            if kind=="rect":
                x,y,w,h,color=vals
                c.setFillColor(HexColor(color));c.rect(x,H-y-h,w,h,stroke=0,fill=1)
            if kind=="text":
                x,y,s,size,color,bold,anchor=vals
                c.setFont("SB" if bold else "Sans",size);c.setFillColor(HexColor(color))
                {"start":c.drawString,"end":c.drawRightString,"middle":c.drawCentredString}[anchor](x,H-y,s)
            if kind=="circle":
                x,y,r,color=vals
                c.setFillColor(HexColor(color));c.circle(x,H-y,r,stroke=0,fill=1)
            if kind=="polyline":
                pts,color,thick=vals
                c.setLineWidth(thick);c.setStrokeColor(HexColor(color));c.setLineJoin(1)
                p=c.beginPath()
                p.moveTo(pts[0][0],H-pts[0][1])
                for a,b in pts[1:]:p.lineTo(a,H-b)
                c.drawPath(p,fill=0,stroke=1)
        c.restoreState()
    def svg(self):
        xml=[f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{self.h}" viewBox="0 0 1000 {self.h}" font-family="Arial, sans-serif">',
             f'<title>{escape(self.title)}</title>',f'<desc>{escape(self.desc)}</desc>']
        for i,(key,vals) in enumerate(self.items):
            if key=="rect":
                x,y,w,h,color=vals
                attrs=f'x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}"/>'
            if key=="text":
                x,y,s,size,color,bold,anchor=vals
                attrs=f'x="{x}" y="{y}" font-size="{size}" fill="{color}" font-weight="{700 if bold else 400}" text-anchor="{anchor}">{escape(s)}</text>'
            if key=="circle":
                x,y,r,color=vals
                attrs=f'cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'
            if key=="polyline":
                pts,color,thick=vals
                p=" ".join(f"{x:.3f},{y:.3f}" for x,y in pts)
                attrs=f'points="{p}" stroke="{color}" stroke-width="{thick}" fill="none" stroke-linejoin="round"/>'
            xml.append(f'<{key} id="element-{i}" {attrs}')
        return "\n".join(xml+["</svg>",""])

def timeline():
    d=Figure("01-schedule","Сроки подготовки пилота","Один столбец соответствует одной неделе. Внутри этапа специалисты работают параллельно.",432)
    d.box(0,0,1000,47,INK)
    d.txt(12,31,"Пакет работ",21,WHITE,True)
    for j in range(4):
        d.mid(325+j*192,31,f"Месяц {j+1}",21,WHITE,True)
    x0=229
    w=48
    for j in range(16):
        d.mid(x0+(j+.5)*w,74,str(j+1),18,GRAY)
    for k,name in enumerate(["Спецификация","Данные и импорт","Ядро, модель, UI","Испытания","Подготовка"]):
        y=85+k*57
        d.box(0,y,1000,56,LIGHT if k%2==0 else WHITE)
        d.txt(12,y+35,name,21,INK,True)
    for j in range(17):
        x=x0+j*w
        d.line([(x,48),(x,370)],GRID,2.2 if j%4==0 else .9)
    for s,color in [(1,BLUE),(2,TEAL)]:
        start=0
        for k,t in enumerate(PHASES):
            y=89+k*57+(s-1)*25
            d.box(x0+w*start+2,y,t[s]*w-4,22,color)
            d.mid(x0+w*(start+t[s]/2),y+17,f"{start+1}–{start+t[s]}",17,WHITE,True)
            start+=t[s]
    d.box(11,395,27,18,BLUE);d.txt(49,411,"С1   Правила, 16 недель",21,INK,True)
    d.box(535,395,27,18,TEAL);d.txt(575,411,"С2   SDD и агент, 12 недель",21,INK,True)
    return d

def balance():
    d=Figure("02-flow","Окупаемость по месяцам","За ноль принят накопленный результат общего рейтинга. Показаны потоки без дисконтирования.",495)
    d.txt(9,27,"Тыс. руб.",19,GRAY,True)
    for x,label,color in [(241,"С1   Правила",BLUE),(533,"С2   SDD и агент",TEAL)]:
        d.line([(x,20),(x+36,20)],color,6)
        d.txt(x+47,27,label,21,color,True)
    X=lambda m:93+m*21.75
    Y=lambda val:164-val*.108
    for y in [-2000,-1500,-1000,-500,0,500,1000]:
        d.line([(X(0),Y(y)),(X(36),Y(y))],GRAY if y==0 else GRID,2.6 if y==0 else 1.3)
        d.right(78,Y(y)+7,fmt(y,0),19,GRAY)
    for m in range(0,37,3):
        d.mid(X(m),440,str(m),19,GRAY)
        d.line([(X(m),412),(X(m),420)],GRAY,1.2)
    d.mid(481,478,"Месяц от начала проекта",21,GRAY,True)
    for z,c in [(ONE,BLUE),(TWO,TEAL)]:
        series=[(X(v["m"]),Y(v["cum"])) for v in z["flows"]]
        d.line(series,c,5.2)
        for m in [0,12,24,36]:
            d.circle(*series[m],5.4,c)
        d.txt(895,series[-1][1]+7,"+"+fmt(z["total"]["net"]),22,c,True)
        b=z["payback"]
        x,y=series[b]
        d.circle(x,y,7,c)
        if b==25:
            d.line([(x,y-6),(x,y-58),(x-70,y-58)],c,1.5)
            d.right(x-12,y-68,"25-й месяц",20,c,True)
        else:
            d.line([(x,y+9),(x,y+61),(x-70,y+61)],c,1.5)
            d.right(x+10,y+87,"34-й месяц",20,c,True)
    return d

def heat():
    d=Figure("03-threshold","Устойчивость приведённого эффекта","Значения NPV даны в тыс. руб. Граница окупаемости проходит между положительными и отрицательными значениями.",425)
    d.box(0,0,1000,58,INK)
    d.txt(10,36,"Строк / мес.",20,WHITE,True)
    d.mid(565,36,"Доля строк с дополнительным разбором",22,WHITE,True)
    for j,p in enumerate([.1,.2,.25,.35,.4,.5]):
        x=145+j*142
        d.mid(x+70,90,pct(p,0),21,INK,True)
        for k,v in enumerate([1000,1200,1500,1600,1800,2100]):
            y=103+k*52
            if not j:d.right(119,y+32,fmt(v,0),21,INK,True)
            val=compute(factor=v/PARAM["volume"],manual=p)["npv"]
            base=v==1800 and p==.25
            bg=TEAL if base else "#C9EAE3" if val>=500 else "#E1F3EE" if val>=0 else "#FCEFE1" if val>=-500 else "#F8DDD8"
            d.box(x,y,140,50,bg)
            d.mid(x+70,y+33,("+" if val>0 else "")+fmt(val,0),22,WHITE if base else TEAL if val>=0 else RED,True)
    return d

def checks():
    d=Figure("04-agent","Контроль решений об импорте","В каждом варианте рассмотрены одни и те же 24 синтетические строки. Решения о публикации не принимались.",388)
    d.box(9,14,24,17,BLUE);d.txt(43,30,"Классические правила",21,INK,True)
    d.box(425,14,24,17,TEAL);d.txt(460,30,"Агент и обязательные проверки",21,INK,True)
    x=320
    for n in range(0,25,4):
        d.line([(x+n*26,58),(x+n*26,330)],GRID,1)
        d.mid(x+n*26,359,str(n),19,GRAY)
    data=[("Верное действие",EXTRA["rules_correct"],EXTRA["correct"]),
          ("Ручной разбор",sum(v["rules"]=="review" for v in AGENT["extra"]["rows"]),EXTRA["actions"]["review"]),
          ("Ошибочный приём",len(EXTRA["rules_unsafe_accepts"]),len(EXTRA["unsafe_accepts"]))]
    for i,(name,u,v) in enumerate(data):
        y=69+i*93
        d.txt(6,y+38,name,22,INK,True)
        for k,(n,color) in enumerate([(u,BLUE),(v,TEAL)]):
            d.box(x,y+k*32,n*26,25,color)
            d.txt(x+n*26+11,y+k*32+20,str(n),21,color,True)
    return d

def performance():
    m=json.loads((CHECK/"Нагрузка"/"N01.json").read_text(encoding="utf-8"))["total"]
    d=Figure("05-load","Обработка потока запросов","Ожидание в очереди входит в секунду по N01. Все результаты относятся к локальному ядру прототипа.",330)
    assert m["correct"]==m["started"]
    for i,(label,count,txt,bg,fg) in enumerate([
        ("До 1 с включительно",m["success_1s"],"Успех по N01","#DAF2EA",TEAL),
        ("Поздний ответ",m["late_correct"],"Истёк срок ответа","#FDECD9",OCHRE),
        ("Отмена в очереди",m["expired"],"Вызов не начинался","#F8DFDC",RED)]):
        x=7+333*i
        d.line([(500,86),(500,119),(x+159,119),(x+159,155)],GRAY,2)
        d.box(x,156,319,163,bg)
        d.mid(x+159,192,label,22,fg,True)
        d.mid(x+159,239,fmt(count,0),37,fg,True)
        d.mid(x+159,271,pct(count/m["offered"],2),21,fg,True)
        d.mid(x+159,301,txt,18,fg)
    d.box(195,0,610,88,INK)
    d.mid(500,35,fmt(m["offered"],0)+" запросов по расписанию",25,WHITE,True)
    d.mid(500,67,"20 раз в секунду в течение 15 минут",21,WHITE)
    return d

def figures(complete=True):
    return [timeline(),balance(),heat(),checks()]+([performance()] if complete else [])

def render(items):
    base=CHART
    for n in ["Рисунки","Исходники"]:(base/n).mkdir(parents=True,exist_ok=True)
    (ROOT/".local"/"stage3").mkdir(parents=True,exist_ok=True)
    w,h=landscape(A4)
    pdf=Canvas(str(base/"Диаграммы_Этап3.pdf"),pagesize=(w,h),invariant=1)
    pdf.setTitle("Технико-экономическое обоснование. Вариант 20")
    pdf.setAuthor("Дьяченко С. С.")
    pdf.setDateFormatter(lambda *args:"D:20261220")
    for i,item in enumerate(items,1):
        (base/"Исходники"/(item.slug+".svg")).write_text(item.svg(),encoding="utf-8")
        tmp=ROOT/".local"/"stage3"/(item.slug+".pdf")
        c=Canvas(str(tmp),pagesize=(1000,item.h),invariant=1)
        item.paint(c,0,0,1000)
        c.showPage();c.save()
        with fitz.open(tmp) as f:
            f[0].get_pixmap(matrix=fitz.Matrix(2.2,2.2)).save(base/"Рисунки"/(item.slug+".png"))
        pdf.bookmarkPage(item.slug)
        pdf.addOutlineEntry(item.title,item.slug)
        pdf.setFont("SB",20);pdf.setFillColor(HexColor(INK));pdf.drawString(31,h-46,f"{i}. {item.title}")
        pdf.setFont("SB",11);pdf.setFillColor(HexColor(TEAL));pdf.drawRightString(w-31,h-43,"ИУС    /    20")
        pdf.setStrokeColor(HexColor(GRID));pdf.line(31,h-61,w-31,h-61)
        item.paint(pdf,32,(h-20-item.h*(w-64)/1000)/2,w-64)
        pdf.setFont("Sans",11);pdf.setFillColor(HexColor(GRAY))
        assert pdfmetrics.stringWidth(item.desc,"Sans",11)<w-61
        pdf.drawString(31,30,item.desc)
        pdf.showPage()
    pdf.save()

if __name__=="__main__":
    render(figures())
