"""Редактируемые диаграммы draw.io и их печатные версии."""
from pathlib import Path
import sys, math
from xml.etree import ElementTree as ET
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/".local"/"stage2-libs"))
import pymupdf as fitz
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4,landscape

OUT=ROOT/"Stage 2"/"Диаграммы"
SRC=OUT/"Исходники"
FONTS=Path("/System/Library/Fonts/Supplemental")
for alias,font in [("Sans","Arial"),("SB","Arial Bold")]:
    pdfmetrics.registerFont(TTFont(alias,str(FONTS/(font+".ttf"))))
INK="#132E47"
NAVY="#163957"
EDGE="#355774"
SLATE="#445F78"
SEA="#0C645F"
GOLD="#854611"
WHITE="#FFFFFF"
COLORS={
  "web":("#EDF4FD","#4975A0",INK), "human":("#183D5E","#183D5E",WHITE),
  "core":("#145C7E","#145C7E",WHITE), "green":("#E2F5F0","#388577","#064F4A"),
  "amber":("#FFF3DB","#B6752F","#754115"),"gray":("#F0F3F6","#8695A4","#283F55"),
  "blue":("#E2EFFA","#4975A0",INK), "danger":("#FCEBE8","#BA624D","#7B2E1B"),
  "plain":(WHITE,"#AABBCB",INK)
}
def wid(s,size,b=False):
    return pdfmetrics.stringWidth(s,"SB" if b else "Sans",size)

def fmt(v):
    return str(round(v,3))


class Sheet:
    def __init__(self,num,title,slug,height,foot):
        self.num,self.title,self.slug,self.h,self.foot=num,title,slug,height,foot
        self.ops=[]
        self.boxes={}
        self.group=None
        self.last=1

    def push(self,tag,*args):
        self.last+=1
        self.ops.append((tag,self.last,self.group,*args))
        return self.last

    def txt(self,x,y,s,size=18,b=False,color=INK,align="center",limit=1000):
        length=wid(s,size,b)
        if length>limit+1:
            print("WIDE",self.slug,s,round(length),limit)
        left=x-(length/2 if align=="center" else length if align=="right" else 0)
        if left<-.1 or left+length>1000.5 or y-size*.55<-.5 or y+size*.55>self.h:
            print("CLIP",self.slug,s,left,y)
        self.push("text",x,y,s,size,b,color,align)

    def block(self,x,y,w,h,c="blue",radius=12,border=1.8):
        self.push("box",x,y,w,h,c,radius,border)

    def start(self,x,y,w,h):
        self.group=self.push("group",x,y,w,h)
        self.boxes[self.group]=(x,y,w,h)

    def end(self):
        self.group=None

    def box(self,x,y,w,h,title,body="",c="blue",ts=21,fs=18,left=False):
        self.start(x,y,w,h)
        self.block(x,y,w,h,c)
        lines=body.split("\n") if body else []
        heads=title.split("\n")
        ht=len(heads)*(ts+4)+len(lines)*(fs+4)+(7 if lines else 0)
        yy=y+(h-ht)/2
        if yy<y-1:print("TALL",title,ht,h)
        anchor=x+15 if left else x+w/2
        for words in heads:
            self.txt(anchor,yy+(ts+4)/2,words,ts,True,COLORS[c][2],"left" if left else "center",w-20)
            yy+=ts+4
        yy+=7
        for line in lines:
            self.txt(anchor,yy+(fs+4)/2,line,fs,False,COLORS[c][2],"left" if left else "center",w-16)
            yy+=fs+4
        self.end()

    def entity(self,x,y,title,lines,c="web",w=270,h=147):
        self.start(x,y,w,h)
        self.block(x,y,w,h,c,6)
        self.txt(x+14,y+23,title,21,True,COLORS[c][2],"left",w-20)
        self.line([(x+1,y+43),(x+w-1,y+43)],color=COLORS[c][1],width=1,arrow=False)
        for i,s in enumerate(lines.split("\n")):
            self.txt(x+14,y+62+24*i,s,17.6,False,COLORS[c][2],"left",w-19)
        self.end()

    def line(self,pts,arrow=True,dash=False,color=EDGE,width=2.3):
        self.push("line",pts,arrow,dash,color,width)

    def tag(self,x,y,label,size=17.5,color=INK,bold=False):
        parts=label.split("\n")
        dy=size+3
        w=max(wid(s,size,bold) for s in parts)+10
        self.block(x-w/2,y-len(parts)*dy/2,w,len(parts)*dy, (WHITE,WHITE,INK),0,0)
        for i,s in enumerate(parts):
            self.txt(x,y+(i-(len(parts)-1)/2)*dy,s,size,bold,color)

    def link(self,pts,txt,x,y,**kw):
        self.line(pts,**kw)
        self.tag(x,y,txt,17)

    def relation(self,pts,beg,last):
        self.line(pts,False,width=2)
        for (x,y),(x2,y2),text in [(pts[0],pts[1],beg),(pts[-1],pts[-2],last)]:
            if x2==x:
                self.txt(x+10,y+(1 if y2>y else -1)*18,text,17.5,True,EDGE,"left")
            else:
                right=x2>x
                self.txt(x+(7 if right else -7),y-16,text,17.5,True,EDGE,"left" if right else "right")

    def lanes(self,names):
        self.xs=[(i+.5)*1000/len(names) for i in range(len(names))]
        w=1000/len(names)-15
        for name,x in zip(names,self.xs):
            self.box(x-w/2,5,w,55,name,"","human",20)
            self.line([(x,60),(x,self.h-10)],arrow=False,dash=True,color="#98ACBF",width=1.7)

    def msg(self,i,j,y,s,color=EDGE,dash=False,fs=17.5):
        x1,x2=self.xs[i],self.xs[j]
        self.line([(x1,y),(x2,y)],dash=dash,color=color,width=2.2)
        self.tag((x1+x2)/2,y-15,s,fs,color)

    def band(self,y,s,c="gray"):
        self.block(7,y-17,986,34,c,4,0)
        self.txt(22,y,s,17.5,True,COLORS[c][2],"left",955)

    def paint(self,canvas,x,y,w):
        """x, y — нижний левый угол. Координаты на схемах заданы от верхнего края."""
        canvas.saveState()
        canvas.translate(x,y)
        canvas.scale(w/1000,w/1000)
        for typ,num,parent,*data in self.ops:
            if typ=="box":
                xx,yy,ww,hh,c,r,weight=data
                fill,stroke,_=COLORS[c] if isinstance(c,str) else c
                canvas.setLineWidth(weight)
                canvas.setFillColor(HexColor(fill))
                canvas.setStrokeColor(HexColor(stroke))
                canvas.roundRect(xx,self.h-yy-hh,ww,hh,r,stroke=int(bool(weight)),fill=1)
            if typ=="text":
                xx,yy,s,size,b,col,al=data
                canvas.setFillColor(HexColor(col))
                canvas.setFont("SB" if b else "Sans",size)
                {"center":canvas.drawCentredString, "left":canvas.drawString,"right":canvas.drawRightString}[al](
                    xx,self.h-yy-size*.345,s)
            if typ=="line":
                pts,arrow,dash,col,weight=data
                canvas.saveState()
                canvas.setLineWidth(weight)
                canvas.setStrokeColor(HexColor(col))
                canvas.setFillColor(HexColor(col))
                if dash:canvas.setDash([8,6])
                p=canvas.beginPath()
                for i,(u,v) in enumerate(pts):
                    (p.moveTo if i==0 else p.lineTo)(u,self.h-v)
                canvas.drawPath(p)
                if arrow:
                    (ax,ay),(bx,by)=pts[-2:]
                    theta=math.atan2(ay-by,bx-ax)
                    p=canvas.beginPath()
                    p.moveTo(bx,self.h-by)
                    for sign in [-1,1]:
                        p.lineTo(bx-12*math.cos(theta+sign*.44),self.h-by-12*math.sin(theta+sign*.44))
                    p.close()
                    canvas.drawPath(p,stroke=0,fill=1)
                canvas.restoreState()
        canvas.restoreState()

    def xml(self,mx):
        page=ET.SubElement(mx,"diagram",id=self.slug,name=f"{self.num}. {self.title}")
        g=ET.SubElement(page,"mxGraphModel",grid="1",gridSize="5",page="1",pageScale="1",pageWidth="1000",pageHeight=str(self.h))
        root=ET.SubElement(g,"root")
        ET.SubElement(root,"mxCell",id="0")
        ET.SubElement(root,"mxCell",id="1",parent="0")
        for typ,num,parent,*data in self.ops:
            el=ET.SubElement(root,"mxCell",id=str(num),parent=str(parent or 1))
            ox,oy=self.boxes[parent][:2] if parent else (0,0)
            def vertex(x,y,w,h,style,value=""):
                el.attrib.update(value=value,style=style,vertex="1")
                ET.SubElement(el,"mxGeometry",{"x":fmt(x-ox),"y":fmt(y-oy),"width":fmt(w),"height":fmt(h),"as":"geometry"})
            if typ=="group":
                vertex(*data,"group;")
            elif typ=="box":
                x,y,w,h,c,r,weight=data
                fill,stroke,_=COLORS[c] if isinstance(c,str) else c
                if not weight:stroke="none"
                vertex(x,y,w,h,f"rounded={int(r!=0)};arcSize=12;fillColor={fill};strokeColor={stroke};strokeWidth={weight};")
            elif typ=="text":
                x,y,s,size,b,col,al=data
                w=wid(s,size,b)+6
                left=x-(w/2 if al=="center" else w if al=="right" else 0)
                vertex(left,y-size*.68,w,size*1.36,"text;strokeColor=none;fillColor=none;html=0;spacing=0;whiteSpace=nowrap;"
                       f"fontFamily=Arial;fontSize={size};fontStyle={int(b)};fontColor={col};align={al};verticalAlign=middle;",s)
            elif typ=="line":
                pts,arrow,dash,col,weight=data
                style=f"endArrow={'block' if arrow else 'none'};startArrow=none;dashed={int(dash)};strokeColor={col};strokeWidth={weight};rounded=0;"
                el.set("edge","1")
                geom=ET.SubElement(el,"mxGeometry",{"relative":"1","as":"geometry"})
                for endpoint,p,pre in (("source",pts[0],"exit"),("target",pts[-1],"entry")):
                    x,y=p
                    if not parent:
                        for k,(nx,ny,nw,nh) in self.boxes.items():
                            if nx<=x<=nx+nw and ny<=y<=ny+nh and (x in (nx,nx+nw) or y in (ny,ny+nh)):
                                style+=f"{pre}X={fmt((x-nx)/nw)};{pre}Y={fmt((y-ny)/nh)};{pre}Perimeter=0;"
                                el.set(endpoint,str(k))
                                break
                    ET.SubElement(geom,"mxPoint",{"x":fmt(x-ox),"y":fmt(y-oy),"as":endpoint+"Point"})
                el.set("style",style)
                if len(pts)>2:
                    waypoints=ET.SubElement(geom,"Array",{"as":"points"})
                    for x,y in pts[1:-1]:
                        ET.SubElement(waypoints,"mxPoint",x=fmt(x-ox),y=fmt(y-oy))

def diagrams():
    items=[]
    def new(title,slug,ht,foot):
        d=Sheet(len(items)+1,title,slug,ht,foot)
        items.append(d)
        return d

    d=new("Контекст системы · C4, уровень 1","01-context",494,
          "Стрелки показывают инициатора взаимодействия. Внешние участники — игрок и администратор.")
    d.box(8,33,226,138,"Игрок","Выбирает платформы,\nоценивает издания,\nоткрывает игры","human")
    d.box(8,323,226,138,"Администратор","Проверяет импорт,\nведёт каталог,\nзапрашивает отчёты","human")
    d.box(376,143,268,208,"Рекомендательная\nсистема","Часть игрового сервиса\n\nОтбор и ранжирование,\nучёт показов, каталог\nи три вида отчётов","core")
    d.box(784,33,208,138,"Учётные записи","Существующий\nсервис входа\nи проверки роли","gray",20)
    d.box(784,323,208,138,"Amazon\nVideo Games","Исходная выгрузка\nтоваров и отзывов","gray")
    d.link([(234,101),(304,101),(304,191),(376,191)],"Запрос,\nоценка",304,145)
    d.link([(234,391),(304,391),(304,301),(376,301)],"Решение,\nпериод",304,346)
    d.link([(644,191),(715,191),(715,101),(784,101)],"Проверка\nсеанса",715,145)
    d.link([(644,301),(715,301),(715,391),(784,391)],"Чтение\nвыгрузки",715,346)
    d.txt(505,47,"Граница проекта",19,True,SEA)
    d.txt(505,78,"Вариант 20",18,False,SLATE)
    d.txt(505,428,"Два режима выдачи",19,True,SEA)
    d.txt(505,458,"Один набор допустимых игр",18,False,SLATE)

    d=new("Функции и потоки данных","02-functions",627,
          "BP01–BP05 — процессы этапа 1. Оценка из карточки возвращается в BP02 при следующем действии игрока.")
    for x,label in [(124,"Вход"),(492,"Действие системы"),(870,"Результат")]:
        d.txt(x,20,label,20,True,SLATE)
    rows=[
      ("Выгрузка и решение\nадминистратора","BP01   Ведение каталога","Проверить издание и отзыв.\nОбновить выбранную запись.","Каталог изданий\nдля BP02 и BP03","E01–E02","amber"),
      ("Издание, балл,\nотзыв по желанию","BP02   Учёт оценок","Проверить балл. Записать событие.\nОбновить профиль и популярность.","История и профиль\nдля BP03 и BP05","E03–E05","blue"),
      ("Платформы, каталог,\nистория и модель","BP03   Подбор игр","Отобрать игры, рассчитать порядок.\nПри отказе сохранить отбор.","До 10 игр и причина\nпорядка для BP04","E06–E12","green"),
      ("Состав подборки,\nподтверждение, клик","BP04   Просмотр","Учесть состав показа один раз.\nОткрыть карточку по переходу.","Карточка для игрока,\nпоказы для BP05","E13–E14","blue"),
      ("Вид отчёта, период,\nоценки и показы","BP05   Отчётность","Отфильтровать события по времени.\nСгруппировать по правилам T2–T4.","Аудитория платформ,\nоценки, показы","E15","green")]
    for i,(a,b,c,e,f,col) in enumerate(rows):
        y=48+i*117
        d.box(7,y,234,99,a,"","gray",18.5)
        d.box(289,y,413,99,b,c,col,20,17.5)
        d.box(751,y,242,99,e,f,"plain",18.5,17)
        d.line([(241,y+49),(289,y+49)])
        d.line([(702,y+49),(751,y+49)])

    d=new("Данные каталога и оценок","03-catalog",609,
          "Число у конца связи показывает кратность сущности на этом конце. PK — первичный ключ, FK — внешний ключ.")
    for x,y,t,fields,c in [
        (8,8,"Игра","PK  game_id\nназвание игры\nжанр","blue"),
        (365,8,"Издание","PK  edition_id\nFK  game_id, platform_id\nназвание, публикация","green"),
        (722,8,"Платформа","PK  platform_id\nкод платформы\nназвание","blue"),
        (8,229,"Игрок","PK  player_id\nключ учётной записи\nверсия профиля","blue"),
        (365,229,"Оценка","PK  event_id\nFK  player_id, edition_id\nбалл, отзыв?, время, seq","green"),
        (722,229,"Строка импорта","PK  source_id\nFK  edition_id? при приёме\nтовар, платформа, партия","amber"),
        (8,452,"Актуальные оценки","Представление\nключ   игрок + издание\nпоследние время, seq","gray"),
        (365,452,"Решение по строке","PK  source_id + версия\nFK  source_id, автор?\nпредложение, итог, время","amber"),
        (722,452,"Внешний отзыв","PK  review_id\nFK  source_id\nтекст, время источника","amber")]:
        d.entity(x,y,t,fields,c)
    d.relation([(278,81),(365,81)],"1","0..*")
    d.relation([(635,81),(722,81)],"0..*","1")
    d.relation([(500,155),(500,229)],"1","0..*")
    d.relation([(278,300),(365,300)],"1","0..*")
    d.relation([(635,122),(678,122),(678,300),(722,300)],"0..1","0..*")
    d.relation([(855,376),(855,452)],"1","0..*")
    d.relation([(761,376),(761,414),(610,414),(610,452)],"1","0..*")
    d.line([(400,376),(400,414),(184,414),(184,452)],dash=True,color=SEA)
    d.tag(286,415,"последняя по паре",17,SEA)

    d=new("Данные запросов, показов и переходов","04-events",604,
          "Позиция относится к запросу. В отчёте T4 участвуют только позиции тех запросов, показ которых подтверждён.")
    for x,y,t,fields,c in [
        (8,8,"Сеанс","PK  session_id\nFK  player_id\nвремя входа","blue"),
        (365,8,"Запрос","PK  request_id\nFK  session_id\nвремя, режим, версии","green"),
        (722,8,"Показ","PK  display_id\nFK  request_id (уник.)\nвремя подтверждения","green"),
        (8,230,"Выбор платформы","PK  request_id +\n       platform_id\nоба поля также FK","web"),
        (365,230,"Позиция","PK  request_id + game_id\nFK  request_id, game_id\nместо 1–10, причина","green"),
        (722,230,"Игра","PK  game_id\nназвание игры\nсвязь с изданиями","web"),
        (8,448,"Платформа","PK  platform_id\nкод и название\nсвязь с изданиями","web"),
        (365,448,"Переход","PK  click_id\nFK  request_id + game_id\nвремя открытия","green")]:
        d.entity(x,y,t,fields,c)
    d.relation([(278,82),(365,82)],"1","0..*")
    d.relation([(635,82),(722,82)],"1","0..1")
    d.relation([(500,155),(500,230)],"1","0..10")
    d.relation([(410,155),(410,191),(147,191),(147,230)],"1","1..*")
    d.relation([(635,303),(722,303)],"0..*","1")
    d.relation([(147,377),(147,448)],"0..*","1")
    d.relation([(500,377),(500,448)],"1","0..*")
    d.box(722,448,270,147,"Ограничения","Место уникально в списке.\nПодтверждение повторно\nвозвращает тот же показ.","amber",20,17.5)

    d=new("Контейнеры · C4, уровень 2","05-containers",646,
          "Стрелки направлены от вызывающего компонента к вызываемому. Отдельно показаны вычисление, обучение и импорт.")
    for a in [
        (8,9,245,126,"Веб-клиент","Браузер, HTML и JS\nИгрок и администратор","web"),
        (376,9,245,126,"API Gateway","HTTPS, проверка сеанса,\nроль, лимиты запросов","human"),
        (744,9,248,126,"Ядро ИУС","Python, модули каталога,\nоценок, подбора, отчётов","core"),
        (8,251,245,133,"Реестр моделей","Хранилище объектов\nВерсии векторов,\nпараметры и метрики","green"),
        (376,251,245,133,"Ранжирование","Python, онлайн-расчёт\nСходство профилей\nи баллы кандидатов","green"),
        (744,251,248,133,"PostgreSQL","Каталог, оценки, показы.\nИзолированная схема\nимпорта и журнал","blue"),
        (8,509,245,128,"Обучение","Пакетное задание Python\nСрез, проверка Q1–Q2,\nновая версия модели","green"),
        (376,509,245,128,"Серверы MCP","Три процесса stdio\nСтрока, справочник,\nпроект решения","amber"),
        (744,509,248,128,"Агент и harness","Фоновый процесс Python\nПроверка одной строки\nбез прав публикации","amber")]:
        d.box(*a,ts=20.5,fs=17.5)
    d.link([(253,73),(376,73)],"HTTPS",314,73)
    d.link([(621,73),(744,73)],"REST",681,73)
    d.link([(782,135),(782,186),(498,186),(498,251)],"ID игр и оценки · RPC",637,186)
    d.link([(925,135),(925,251)],"SQL",925,193)
    d.link([(376,317),(253,317)],"Версия",314,317)
    d.link([(132,509),(132,384)],"Запись",132,445)
    d.link([(224,509),(224,445),(808,445),(808,384)],"Чтение среза · SQL",496,445)
    d.link([(925,509),(925,384)],"Черновик\nи аудит",925,447)
    d.link([(744,573),(621,573)],"JSON-RPC",681,573)

    d=new("Последовательность подбора и учёта показа","06-sequence",732,
          "Сплошная стрелка — вызов, пунктир — ответ. Зелёные строки описывают общий путь, оранжевые — условия ветвления.")
    d.lanes(["Интерфейс","Шлюз и ядро","Хранилище","Ранжирование"])
    d.msg(0,1,104,"1. Платформы, сеанс")
    d.msg(1,2,146,"2. Профиль, каталог")
    d.msg(2,1,189,"3. Единый срез",dash=True)
    d.band(222,"A1 → U9    История не прочитана → сообщение об ошибке. Запрос завершён без списка.","danger")
    d.band(266,"A2    Только доступные издания. Исключить оценённые игры. Объединить по коду игры.","green")
    d.band(310,"B0    Нет допустимых игр → пустой ответ. Нет оценок → сразу перейти к A4.","amber")
    d.msg(1,3,363,"4. История и множество допустимых игр")
    d.msg(3,1,408,"5. Баллы и версия модели либо причина отказа",dash=True)
    d.band(442,"A3 → A5    Полный корректный ответ за 500 мс → балл, популярность, затем код игры.","green")
    d.band(486,"A4    Сбой, нехватка данных или запрет версии → популярность тех же игр, затем код.","amber")
    d.msg(1,2,542,"6. Запрос и позиции")
    d.msg(1,0,583,"7. До 10 игр, причины",dash=True)
    d.msg(0,1,624,"8. Список отрисован")
    d.msg(1,2,665,"9. Один показ",color=SEA)
    d.msg(2,1,706,"10. Номер показа",dash=True)
    d.msg(1,0,706,"11. Подтверждение",dash=True)

    d=new("Развёртывание и границы доступа","07-deployment",648,
          "Проектная конфигурация. Предлагаемое число реплик требует проверки под нагрузкой и при отказе одного узла.")
    for y,title,c in [(25,"Публичная сеть и вход в сервис","gray"),(253,"Закрытая сеть приложений","blue"),
                      (481,"Зона хранения и фоновых задач","green")]:
        d.block(7,y-17,986,34,c,4,0)
        d.txt(310,y,title,17.5,True,COLORS[c][2])
    for x,y,t,b,c in [
        (8,60,"Устройство","Браузер\nТолько HTTPS","web"),
        (381,60,"Пограничный узел","Балансировщик\nДве реплики шлюза","human"),
        (754,60,"Сервис входа","Проверка сеанса\nи срока действия","gray"),
        (8,288,"Расчёт баллов","Две реплики, CPU\nМодель в памяти","green"),
        (381,288,"Приложение","Два экземпляра ядра\nбез локальных сессий","core"),
        (754,288,"Наблюдение","Метрики и трассы\nЖурнал без отзывов","gray"),
        (8,516,"Обучение","Планировщик, CPU\nРеестр снимков","green"),
        (381,516,"Данные","PostgreSQL, реплика\nи резервные копии","blue"),
        (754,516,"Импорт","Изолированный узел\nАгент, harness, MCP","amber")]:
        d.box(x,y,238,114,t,b,c,20,18)
    d.link([(246,117),(381,117)],"TLS",313,117)
    d.link([(619,117),(754,117)],"Проверка",687,117)
    d.line([(500,174),(500,288)])
    d.tag(500,204,"mTLS · роль")
    d.link([(381,345),(246,345)],"RPC",313,345)
    d.link([(619,345),(754,345)],"Сигналы",687,345)
    d.line([(127,402),(127,516)])
    d.tag(127,433,"Загрузка версии")
    d.line([(500,402),(500,516)])
    d.tag(500,433,"SQL · TLS")
    d.line([(873,516),(873,402)])
    d.tag(873,433,"Аудит")
    d.link([(246,573),(381,573)],"Только\nчтение",313,573)
    d.link([(754,573),(619,573)],"Схема\nимпорта",687,573)

    d=new("Подготовка издания и подтверждение человеком","08-agent",713,
          "Ветка для VG-101. При подозрительном тексте harness прекращает вызовы после чтения и оставляет строку на проверке.")
    d.lanes(["Администратор","Ядро ИУС","Harness","Агент","MCP-серверы"])
    d.msg(0,1,104,"1. Ввод партии")
    d.msg(1,2,146,"2. Код строки")
    d.msg(2,4,188,"3. source.read · одна строка")
    d.msg(4,2,230,"4. Поля без текста отзыва",dash=True)
    d.band(262,"Фильтр    Проверить схему, код строки, размер и признаки посторонних инструкций.","amber")
    d.msg(2,3,313,"5. Наблюдение")
    d.msg(3,2,355,"6. Запрос сверки",dash=True)
    d.msg(2,4,397,"7. catalog.lookup · игра и платформа")
    d.msg(2,3,439,"8. Результат")
    d.msg(3,2,481,"9. Предложение",dash=True)
    d.msg(2,4,523,"10. draft.prepare · проверка проекта")
    d.msg(2,1,565,"11. Проект, лог",dash=True)
    d.msg(1,0,607,"12. Предпросмотр",dash=True)
    d.band(640,"Human-gate    Публикация возможна только после явного решения администратора по этой версии.","green")
    d.msg(0,1,691,"13. Решение",color=SEA)
    d.tag(626,686,"Ядро повторно проверяет права и версию и записывает итог.",18,SEA)
    return items


def export():
    (ROOT/".local").mkdir(exist_ok=True)
    SRC.mkdir(parents=True,exist_ok=True)
    folder=OUT/"Рисунки"
    folder.mkdir(exist_ok=True)
    pages=diagrams()
    mx=ET.Element("mxfile",host="app.diagrams.net",type="device",pages=str(len(pages)))
    W,H=landscape(A4)
    atlas=Canvas(str(OUT/"Архитектура_Этап2.pdf"),pagesize=(W,H),invariant=1)
    atlas.setTitle("Вариант 20 · Архитектура рекомендательной системы")
    atlas.setAuthor("Дьяченко С. С.")
    atlas.setDateFormatter(lambda *args:"D:20261220")
    for d in pages:
        d.xml(mx)
        temp=ROOT/".local"/("stage2-"+d.slug+".pdf")
        c=Canvas(str(temp),pagesize=(1000,d.h),invariant=1)
        d.paint(c,0,0,1000)
        c.showPage()
        c.save()
        doc=fitz.open(temp)
        doc[0].get_pixmap(matrix=fitz.Matrix(2.25,2.25)).save(str(folder/(d.slug+".png")))
        doc.close()
        atlas.bookmarkPage(d.slug)
        atlas.addOutlineEntry(d.title,d.slug)
        atlas.setFillColor(HexColor(INK))
        atlas.setFont("SB",18)
        atlas.drawString(32,H-36,d.title)
        atlas.setFillColor(HexColor(SEA))
        atlas.setFont("SB",12)
        atlas.drawRightString(W-32,H-35,"ИУС   /   20      ·      %02d"%d.num)
        atlas.setStrokeColor(HexColor("#BACAD4"))
        atlas.line(32,H-48,W-32,H-48)
        atlas.setFillColor(HexColor(SLATE))
        atlas.setFont("Sans",10.5)
        atlas.drawString(32,21,d.foot)
        assert wid(d.foot,10.5)<W-60,d.foot
        width=min(W-70,(H-101)/d.h*1000)
        d.paint(atlas,(W-width)/2,40+(H-101-d.h*width/1000)/2,width)
        atlas.showPage()
    atlas.save()
    ET.indent(mx)
    ET.ElementTree(mx).write(SRC/"architecture.drawio",encoding="utf-8",xml_declaration=True)


if __name__=="__main__":
    export()
