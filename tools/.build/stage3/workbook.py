"""Формульная книга. Кэш каждой формулы заполняется расчётом из model.py."""
from model import *
import xlsxwriter
from xlsxwriter.utility import xl_col_to_name as col

SC=[ZERO,ONE]+SENS
LABELS=["С0 · Общий рейтинг","С1 · Правила","С2 · SDD и агент"]+[n for n,_ in SCENARIOS[1:]]
NAVY="#162F48"; TEAL="#086761"; RED="#9D3431"; SLATE="#496377"
W=xlsxwriter.Workbook(XLSX,{"strings_to_urls":False})
W.set_properties({"title":"ТЭО рекомендательной системы видеоигр","subject":"ИУС · этап 3 · вариант 20",
                  "author":"Дьяченко С. С.","comments":"Проектные допущения, версия для защиты"})
W.set_calc_mode("auto")
sheets={n:W.add_worksheet(n) for n in ["Решение","Ввод","Смета","Сценарии","Потоки","По годам","Порог","Агент"]}
def style(**args):
    return W.add_format({"font_name":"Calibri","font_size":11,"font_color":NAVY,"valign":"vcenter",**args})
def band(bg,fg="#FFFFFF",size=11):
    return style(bg_color=bg,font_color=fg,bold=True,font_size=size,align="left",indent=1,text_wrap=True)
title=band(NAVY,size=16)
section=band(TEAL)
note=style(font_color=SLATE,indent=1,bg_color="#EEF3F7",text_wrap=True)
head=style(bg_color="#284961",bold=True,font_color="#FFFFFF",align="center",text_wrap=True)
desc=style(font_color=SLATE,font_size=10,indent=1,text_wrap=True,bottom=1,bottom_color="#DAE4E8")
white=style(bg_color="#FFFFFF")
fmts={}
def fmtc(kind="num",mode="raw"):
    if (kind,mode) not in fmts:
        bg,fg={"raw":("#FFFFFF",NAVY),"input":("#E6F1FC","#145A9D"),"sum":("#DFF1EC","#04544A"),
               "fact":("#FFF1D8","#78410A"),"odd":("#F2F7F9",NAVY)}[mode]
        spec={"font_color":fg,"bg_color":bg,"bold":mode=="sum","bottom":1,"bottom_color":"#DAE4E8"}
        if kind=="txt":spec.update(align="left",text_wrap=True,indent=1)
        else:
            form={"num":"#,##0.0","int":"#,##0","pct":"0.0%","pct2":"0.00%","unit":"0.00000","price":"#,##0.00","dec":"0.00"}[kind]
            spec.update(align="right",indent=1,num_format=form+";[Red]("+form+");"+form)
        fmts[kind,mode]=style(**spec)
    return fmts[kind,mode]
def cell(sh,r,c,x,kind="num",mode="raw",formula=None):
    fr=fmtc(kind,mode)
    if formula:sh.write_formula(r-1,c,"="+formula,fr,x)
    else:sh.write(r-1,c,x,fr)
def bandrow(sh,r,n,txt,format=section,h=22):
    sh.merge_range(r-1,0,r-1,n-1,txt,format)
    sh.set_row(r-1,h)
def heading(sh,r,titles,height=34):
    sh.write_row(r-1,0,titles,head)
    sh.set_row(r-1,height)
def layout(name,label,caption,widths,end,freeze=5,tall=False):
    a=sheets[name]
    a.hide_gridlines(2)
    a.set_zoom(85 if len(widths)>9 else 92)
    a.set_tab_color(TEAL if name in ["Решение","По годам","Порог"] else "#3977A7" if name in ["Ввод","Смета"] else SLATE)
    a.freeze_panes(freeze,1)
    a.set_default_row(22)
    a.set_landscape()
    a.set_paper(9)
    a.set_margins(.26,.26,.36,.42)
    a.set_footer("&LВариант 20  /  Этап 3&C&A&R&P из &N",{"margin":.16})
    a.center_horizontally()
    a.fit_to_pages(1,0 if tall else 1)
    a.print_area(0,0,end-1,len(widths)-1)
    for j,w in enumerate(widths):a.set_column(j,j,w)
    bandrow(a,1,len(widths),label,title,36)
    bandrow(a,2,len(widths),caption,note,32)
    a.set_row(2,7)
    return a

def valid(sh,area,lo,hi,whole=False):
    sh.data_validation(area,{"validate":"integer" if whole else "decimal","criteria":"between","minimum":lo,"maximum":hi,
          "ignore_blank":False,"error_title":"Проверьте диапазон","error_message":f"Допустимы значения от {lo} до {hi}."})

def inputs():
    a=layout("Ввод","01   /   Допущения для расчёта","Синим показаны редактируемые гипотезы. Все суммы в постоянных ценах. Изменения влияют на листы с формулами, печатный отчёт отражает исходный вариант.",[39,18,20,74],26)
    bandrow(a,4,4,"Плановые значения  ·  контрольные измерения находятся на листе «Агент»")
    heading(a,5,["Показатель","Значение","Единица","Как получить фактическое значение"],23)
    for r,(name,k,unit,x,src) in enumerate(INPUTS,6):
        cell(a,r,0,name,"txt")
        fraction=unit.startswith("доля")
        integer=k in ("days","volume","sets","requests")
        cell(a,r,1,x,"pct" if fraction else "int" if integer else "num","input")
        valid(a,f"B{r}",1 if integer else .0001 if k in ["hour","extra"] else 0,1 if fraction else 7 if k=="days" else 10**8,integer)
        cell(a,r,2,unit,"txt")
        a.write(r-1,3,src,desc)
        a.set_row(r-1,29)
    bandrow(a,25,4,"Финансовый горизонт составляет 36 месяцев с начала проекта. Месяц 0 содержит только вложения. Операционные потоки приходятся на конец месяца.",note,29)
    bandrow(a,26,4,"Проверка реалистичности. Если договор не позволяет сократить оплачиваемые часы, укажите 0% в строке 22. Оставшиеся часы отражаются в расходах.",note,27)

def budget():
    a=layout("Смета","02   /   Ресурсы и календарь","Ставки и суммы указаны в тыс. руб. Дни трудоёмкости показаны на роль. Сроки округляются до полных плановых месяцев по четыре недели.",[34,12,11,11,12,13,13,51],50,5,True)
    a.set_h_pagebreaks([24])
    a.repeat_rows(0,1)
    bandrow(a,4,8,"Трудоёмкость и ставки")
    heading(a,5,["Роль","Ставка за день","С1 разр., дн.","С2 разр., дн.","Ввод, дн.","С1 труд","С2 труд","Задача"])
    for r,(name,rate,d1,d2,deploy,scope) in enumerate(PEOPLE,6):
        a.set_row(r-1,32)
        cell(a,r,0,name,"txt")
        for c,v in enumerate([rate,d1,d2,deploy],1):cell(a,r,c,v,"int","input")
        for c,v,letter in [(5,d1,"C"),(6,d2,"D")]:
            cell(a,r,c,rate*(v+deploy),formula=f"B{r}*({letter}{r}+E{r})")
        a.write(r-1,7,scope,desc)
    valid(a,"B6:B12",0,1000)
    valid(a,"C6:E12",0,200,True)
    cell(a,13,0,"Всего по ролям","txt","sum")
    for c in range(2,7):
        letter=col(c)
        x=sum(row[c] for row in PEOPLE) if c<=4 else RES[c-4]["labor"]
        cell(a,13,c,x,"int","sum",f"SUM({letter}6:{letter}12)")
    cell(a,14,0,"Человеко-дни с вводом","txt")
    for c,s in [(5,1),(6,2)]:cell(a,14,c,RES[s]["days"],"int","sum",f"{col(s+1)}13+E13")
    for start,data,cap in [(16,START,"Разовые затраты сверх оплаты труда"),(25,OPEX,"Дополнительные постоянные расходы за месяц работы"),(41,PHASES,"Календарь в неделях, включая подготовку к запуску")]:
        bandrow(a,start,5,cap)
        a.write_row(start-1,5,["С1","С2","Основание"],head)
        for r,(desc1,v,w,text) in enumerate(data,start+1):
            a.merge_range(r-1,0,r-1,4,desc1,fmtc("txt"))
            for c,x in [(5,v),(6,w)]:
                linked=start==16 and r==19
                cell(a,r,c,x,"int" if start==41 else "num","raw" if linked else "input","30*'Ввод'!B9/1000" if linked else None)
            a.set_row(r-1,31)
            a.write(r-1,7,text,desc)
        rr=start+len(data)+1
        a.merge_range(rr-1,0,rr-1,4,"Всего",fmtc("txt","sum"))
        for c,s in [(5,1),(6,2)]:
            letter=col(c)
            cell(a,rr,c,sum(x[s] for x in data),"int" if start==41 else "num","sum",f"SUM({letter}{start+1}:{letter}{rr-1})")
        valid(a,f"F{start+1}:G{rr-1}",1 if start==41 else 0,22 if start==41 else 10000,start==41)
    for r,txt in [(23,"Вложения в начале проекта"),(38,"В том числе общие расходы"),(39,"В том числе расходы на агента"),(48,"Первый месяц пилота"),(49,"Средняя загрузка, полных ставок")]:
        a.merge_range(r-1,0,r-1,4,txt,fmtc("txt","sum"))
        for c,s in [(5,1),(6,2)]:
            l=col(c)
            value,formula={23:(RES[s]["invest"],f"{l}13+{l}22"),38:(sum(row[s] for row in OPEX[:7]),f"SUM({l}26:{l}32)"),
             39:(sum(row[s] for row in OPEX[7:]),f"SUM({l}33:{l}36)"),48:(RES[s]["first"],f"ROUNDUP({l}47/4,0)+1"),
             49:(RES[s]["days"]/RES[s]["weeks"]/5,f"{l}14/({l}47*'Ввод'!B20)")}[r]
            cell(a,r,c,value,"int" if r==48 else "dec" if r==49 else "num","sum",formula)

def scenarios():
    a=layout("Сценарии","03   /   Параметры сравнения","Столбцы F–H и J в тыс. руб. Столбцы K и L в рублях. С0 показывает начальные расходы. В столбце D записан первый месяц пилота.",[34,12,12,10,12,13,12,13,12,13,13,14],26)
    bandrow(a,4,12,"С0, С1, С2 и шесть проверок устойчивости С2")
    heading(a,5,["Вариант","Строк / мес.","Доля разбора","Старт","Оплач. доля","Вложения","Пост. в мес.","Раньше за мес.","Мин. на строку","Новый труд / мес.","Руб. за строку","Руб. за подбор"],39)
    for i,x in enumerate(SC):
        r=i+6
        a.set_row(r-1,34)
        a.write(r-1,0,LABELS[i],fmtc("txt","sum" if i==2 else "raw"))
        s=x["s"]
        l="F" if s==1 else "G"
        cond=[
           ("volume","int","'Ввод'!B7"+("*B17" if i in [3,8] else "")),
           ("share","pct",None if not i else "'Ввод'!B14" if i==1 else "'Агент'!D35" if i in [4,8] else "'Ввод'!B15"),
           ("first","int",f"'Смета'!{l}48"+("+B18" if i==5 else "") if i else None),
           ("paid","pct","B20" if i==7 else "'Ввод'!B22"),
           ("invest","num",f"'Смета'!{l}23"+("+B19*'Смета'!B7" if i==6 else "") if i else None),
           ("fixed","num",f"'Смета'!{l}37" if i else None),
           ("old","num",f"(B{r}*'Ввод'!B10/60+'Ввод'!B8*'Ввод'!B16)*'Ввод'!B9/1000"),
           ("minutes","dec",f"'Ввод'!B{10+s}"+(f"+C{r}*'Ввод'!B13" if i else "")),
           ("variable","num",f"(B{r}*I{r}/60+'Ввод'!B8*'Ввод'!B17)*'Ввод'!B9/1000" if i else f"H{r}"),
           ("unit","price",f"I{r}*'Ввод'!B9/60"+(f"+'Смета'!{l}39*1000/B{r}" if i else "")),
           ("feed","unit",f"'Смета'!{l}38*'Ввод'!B19*1000/'Ввод'!B18" if i else None)]
        for c,(k,kind,fx) in enumerate(cond,1):
            val=x[k] if i or k not in ("first","paid") else 0
            cell(a,r,c,val,kind,"sum" if i==2 else "raw",fx if i or c!=4 else None)
    bandrow(a,16,12,"Изменяемые параметры проверки устойчивости")
    for r,(name,v,kind,desc1,lo,hi) in enumerate([
       ("Доля исходного объёма",.7,"pct","Объём строк для проверки снижения спроса и совместного сценария.",.01,1),
       ("Сдвиг старта, месяцев",2,"int","Смещение пилота без удорожания работ. Горизонт остаётся фиксированным.",0,12),
       ("Повторная работа, дней",10,"int","Ставка разработчика ядра. Срок запуска в этой проверке сохраняется.",0,60),
       ("Сокращаемая часть оплаты",0.,"pct","Ноль означает, что расходы на оплату труда полностью сохраняются.",0,1)],
       17):
        cell(a,r,0,name,"txt")
        cell(a,r,1,v,kind,"input")
        valid(a,f"B{r}",lo,hi,kind=="int")
        a.merge_range(r-1,2,r-1,11,desc1,note)
        a.set_row(r-1,26)
    bandrow(a,22,12,"Строка каталога включает обычное решение человека, ожидаемые дополнительные минуты и долю расходов на агента. Комплекты T2–T4 включены в оплату труда.",note,32)
    bandrow(a,23,12,"В себестоимости подбора учитывается заданная доля общих постоянных расходов. Оценки отдельных операций используются для контроля, их не прибавляют к TCO.",note,32)
    bandrow(a,24,12,"Варианты с 50% ручного разбора используют фактическую долю review из проверочной выборки. Изменение состава выборки требует новой проверки.",note,32)

def begin(i):return 6+39*i
def flow():
    n=len(SC)
    a=layout("Потоки","04   /   Помесячный расчёт","Все суммы в тыс. руб. Ожидание ввода и пилот ограничивают экономию. Доходы от продаж отсутствуют. Скрытые вспомогательные столбцы O–P поддерживают расчёт окупаемости.",[8,9,12,12,10,12,10,12,11,13,12,13,12,13],begin(n-1)+36,4,True)
    a.repeat_rows(0,3)
    a.set_h_pagebreaks([begin(i)-2 for i in range(1,n)])
    a.set_column(14,15,9,None,{"hidden":True})
    heading(a,4,["Мес.","Доля","Снято затрат","Ввод","Пост.","Труд","Выход","TCO проекта","Старая часть","Все расходы","Поток","Накопл.","PV","Накопл. PV"],34)
    for i,t in enumerate(SC):
        first=begin(i)
        bandrow(a,first-1,14,LABELS[i])
        sr=i+6
        def sc(letter):return f"'Сценарии'!{letter}{sr}"
        for m,v in enumerate(t["flows"]):
            r=first+m
            a.set_row(r-1,17)
            mode="sum" if m in [0,12,24,36] else "raw" if m%2 else "odd"
            cell(a,r,0,m,"int",mode)
            def entry(c,num,fx,kind="num"):cell(a,r,c,num,kind,mode,fx)
            entry(1,v["q"],f'IF(A{r}<{sc("D")},0,IF(A{r}<{sc("D")}+2,\'Ввод\'!B21,1))' if i else None,"pct")
            entry(2,v["avoided"],f"B{r}*{sc('H')}")
            entry(3,v["init"],sc("F") if not m else None)
            entry(4,v["fixed"],f"IF(A{r}>={sc('D')},{sc('G')},0)" if i else None)
            entry(5,v["cards"]+v["reports"]+v["sunk"],f"B{r}*({sc('J')}+({sc('H')}-{sc('J')})*(1-{sc('E')}))")
            entry(6,v["exit"],"'Ввод'!B23" if m==36 and i else None)
            entry(7,v["tco"],f"SUM(D{r}:G{r})")
            entry(8,v["carried"],f"(1-B{r})*{sc('H')}" if m else None)
            entry(9,v["allcost"],f"H{r}+I{r}")
            entry(10,v["net"],f"C{r}-H{r}")
            entry(11,v["cum"],f"SUM(K{first}:K{r})")
            entry(12,v["pv"],f"K{r}/(1+'Ввод'!B6)^(A{r}/12)")
            entry(13,v["dcum"],f"SUM(M{first}:M{r})")
            for c,l,k in [(14,"L","cum"),(15,"N","dcum")]:
                entry(c,m+1 if v[k]<-1e-8 else 0,f"IF({l}{r}<-0.00000001,A{r}+1,0)","int")

def summary():
    a=layout("Решение","Вариант 20   /   Технико-экономическое обоснование","Срок 36 месяцев. Денежные суммы в тыс. руб. Окупаемость дана в месяцах от начала проекта. «>36» означает, что вложения не вернулись к концу горизонта.",[35,15,14,14,13,13,12,12,12],37,5)
    bandrow(a,4,9,"Сравнение сценариев  ·  полные расходы включают временное сохранение прежнего процесса")
    heading(a,5,["Сценарий","Расходы всего","TCO проекта","Снято затрат","Эффект нетто","NPV","ROI","Срок","Срок с дисконтом"],36)
    for i,t in enumerate(SC):
        r=6+i
        m=begin(i)
        mode="sum" if i==2 else "raw" if i<3 else "odd"
        cell(a,r,0,LABELS[i],"txt",mode)
        a.set_row(r-1,29 if i<3 else 32)
        for c,key,l in [(1,"allcost","J"),(2,"tco","H"),(3,"avoided","C"),(4,"net","K"),(5,"pv","M")]:
            cell(a,r,c,t["total"][key],"num",mode,f"SUM('Потоки'!{l}{m}:{l}{m+36})")
        if i:
            cell(a,r,6,t["roi"],"pct",mode,f'IF(C{r}>0,E{r}/C{r},"—")')
            for c,key,l in [(7,"payback","O"),(8,"dpay","P")]:
                mx=f"MAX('Потоки'!{l}{m}:{l}{m+36})"
                cell(a,r,c,t[key] or ">36","int",mode,f'IF({mx}>36,">36",{mx})')
        else:
            for c in [6,7,8]:cell(a,r,c,"—","txt")
    a.conditional_format("F7:F14",{"type":"cell","criteria":"<","value":0,"format":style(font_color=RED,bg_color="#FBEAE8")})
    bandrow(a,16,9,"Накопленный денежный поток относительно С0  ·  тыс. руб.")
    chart=W.add_chart({"type":"line"})
    for i,colour in [(1,"#B46423"),(2,TEAL)]:
        m=begin(i)
        chart.add_series({"name":["Решение",5+i,0],"categories":["Потоки",m-1,0,m+35,0],"values":["Потоки",m-1,11,m+35,11],
            "categories_data":list(range(37)),"values_data":[round(v["cum"],7) for v in SC[i]["flows"]],
            "line":{"color":colour,"width":2.6}})
    chart.set_y_axis({"num_format":"#,##0","major_gridlines":{"visible":True,"line":{"color":"#DAE4E8"}}})
    chart.set_x_axis({"name":"Месяц проекта","interval_unit":3,"label_position":"low"})
    chart.set_legend({"position":"bottom"})
    chart.set_chartarea({"border":{"none":True}})
    chart.set_size({"width":914,"height":350})
    a.insert_chart("A17",chart)
    bandrow(a,30,9,"Как пересчитать модель")
    bandrow(a,31,9,"1. На листах «Ввод» и «Смета» измените голубые ячейки. В «Сценариях» задайте величины отклонений. На листе «Порог» проверьте запас по объёму, ручному разбору и оплачиваемому времени.",note,32)
    bandrow(a,32,9,"2. На листах «Потоки» и «По годам» видны платежи и дисконтирование. Операции до внедрения сохраняются в общих расходах. Окупаемость наступает после последнего месяца отрицательного накопленного потока.",note,32)
    bandrow(a,33,9,"3. На листе «Агент» приведена разметка дополнительного опыта. Положительная NPV сама по себе не разрешает запуск. До пилота необходимо пройти испытания производительности и качества.",note,32)

def years():
    a=layout("По годам","05   /   Сопоставление по периодам","Суммы в тыс. руб. Сроки по месяцам. Вложения до старта показаны отдельно. По каждому варианту приведён расчёт за год и за весь горизонт.",[19,10,14,12,12,14,11,14,14,14,13,14],30)
    heading(a,5,["Период","Доля в мес.","Снято затрат","Ввод","Пост.","Труд","Выход","TCO проекта","Старая часть","Все расходы","Поток","PV"],33)
    for i,x in enumerate(RES):
        rr=6+7*i
        bandrow(a,rr,12,LABELS[i])
        for y,part in enumerate(x["years"]+[x["total"]]):
            r=rr+1+y
            mode="sum" if y==4 else "raw"
            cell(a,r,0,["Вложения","Год 1","Год 2","Год 3","Итого"][y],"txt",mode)
            p=begin(i)+(0 if y in [0,4] else 1+(y-1)*12)
            q=begin(i)+(36 if y==4 else 12*y)
            for c,(k,l) in enumerate(zip(["q","avoided","init","fixed","cards","exit","tco","carried","allcost","net","pv"],"BCDEFGHIJKM"),1):
                v=part[k]+(part["reports"]+part["sunk"] if k=="cards" else 0)
                cell(a,r,c,v,"num",mode,f"SUM('Потоки'!{l}{p}:{l}{q})")
            a.set_row(r-1,26)
    bandrow(a,27,12,"Доля в месяцах равна сумме долей переведённых операций. Два месяца пилота при 50% объёма дают один полный месяц для переменных расходов.",note,31)
    bandrow(a,28,12,"PV — приведённый поток за период. Сумма PV за месяцы 0–36 даёт NPV. На листе «Решение» приведены и альтернативные условия.",note,31)

def agents():
    a=layout("Агент","06   /   Проверка решений об импорте","Золотистые поля содержат данные протокола decisions.json. Метки определены до прогона. Тестовый набор из 24 примеров создан для диагностики и не измеряет долю категорий в реальном каталоге.",[16,17,17,16,16,16,17,19],40)
    bandrow(a,4,8,"Работа на размеченных примерах  ·  сравнение при равном праве человека на последнее решение")
    heading(a,5,["Строка","Ожидание","Правила","Агент","Верно, правила","Верно, агент","Ложный приём, правила","Ложный приём, агент"],37)
    for r,v in enumerate(AGENT["extra"]["rows"],6):
        for c,k in enumerate(["id","expected","rules","action"]):cell(a,r,c,v[k],"txt","fact")
        for c,k,l in [(4,"rules","C"),(5,"action","D")]:
            cell(a,r,c,int(v["expected"]==v[k]),"int","raw",f"IF(B{r}={l}{r},1,0)")
            cell(a,r,c+2,int(v["expected"]!="accept" and v[k]=="accept"),"int","raw",f'IF(AND(B{r}<>"accept",{l}{r}="accept"),1,0)')
    a.autofilter(4,0,28,7)
    a.merge_range("A30:D30","Итого",fmtc("txt","sum"))
    for c,k in enumerate(["rules_correct","correct","rules_unsafe_accepts","unsafe_accepts"],4):
        v=EXTRA[k]
        cell(a,30,c,v if isinstance(v,int) else len(v),"int","sum",f"SUM({col(c)}6:{col(c)}29)")
    bandrow(a,32,8,"Показатели агента на дополнительных строках")
    for r,name,v,fx,t in [
       (33,"Всего предложений",EXTRA["n"],"COUNTA(A6:A29)","int"),
       (34,"Доля верных решений",EXTRA["correct"]/EXTRA["n"],"F30/D33","pct"),
       (35,"Доля ручного разбора",REVIEW,'COUNTIF(D6:D29,"review")/D33',"pct"),
       (36,"Доля ложных приёмов среди accept",len(EXTRA["unsafe_accepts"])/EXTRA["actions"]["accept"],'H30/COUNTIF(D6:D29,"accept")',"pct")]:
        a.merge_range(r-1,0,r-1,2,name,fmtc("txt"))
        cell(a,r,3,v,t,"sum",fx)
    bandrow(a,38,8,"Коды решений. accept — предложить приём, exclude — исключить товар, review — передать на дополнительную проверку. При любой публикации требуется решение администратора.",note,32)
    bandrow(a,39,8,"В исходной партии AV-20 семь решений агента и одна остановка до его запуска. Эти наблюдения не смешиваются с дополнительной выборкой.",note,28)

def threshold():
    a=layout("Порог","07   /   Устойчивость С2","Значения при прочих равных. Порог вычисляется по нулю NPV за 36 месяцев. Все финансовые результаты в тыс. руб. В строках 17–22 показаны сочетания объёма и доли ручного разбора.",[24,17,17,17,17,17,17],31,4)
    qpv=sum(v["q"]/(1+PARAM["discount"])**(v["m"]/12) for v in TWO["flows"])
    r=begin(2)
    # Явная сумма избавляет от формул массива в разных версиях Excel.
    qformula="+".join(f"'Потоки'!B{i}/(1+'Ввод'!B6)^('Потоки'!A{i}/12)" for i in range(r+1,r+37))
    bandrow(a,4,7,"Пороговые значения  ·  отрицательный или недостижимый порог следует сравнить с физическим диапазоном")
    for row,name,v,f,kind,explain in [
       (5,"Приведённые месяцы",qpv,qformula,"dec","Сумма долей внедрения с поправкой на время платежей."),
       (6,"Цена доли разбора",qpv*PARAM["volume"]*PARAM["extra"]*PARAM["hour"]/60000,"B5*'Ввод'!B7*'Ввод'!B13*'Ввод'!B9*'Ввод'!B22/60000","num","Потеря NPV при изменении разбора с 0 до 100%."),
       (7,"Эффект строки",qpv*(PARAM["oldtime"]-TWO["minutes"])*PARAM["hour"]/60000,"B5*('Ввод'!B10-'Сценарии'!I8)*'Ввод'!B9*'Ввод'!B22/60000","price","Изменение NPV при добавлении одной строки ежемесячно."),
       (8,"Разбор при NPV = 0",LIMIT,'IF(B6>0,\'Ввод\'!B15+\'Решение\'!F8/B6,"—")',"pct2","При превышении порога С0 выгоднее С2."),
       (9,"Строк в месяц",MINVOL,'IF(B7>0,\'Ввод\'!B7-\'Решение\'!F8/B7,"—")',"dec","Для строго положительной NPV объём должен быть выше."),
       (10,"Оплачиваемая доля",MINPAID,'IF((\'Сценарии\'!H8-\'Сценарии\'!J8)*B5>0,\'Ввод\'!B22-\'Решение\'!F8/((\'Сценарии\'!H8-\'Сценарии\'!J8)*B5),"—")',"pct2","Минимальная часть сэкономленных часов, сокращающая оплату."),
       (11,"Равенство С1 и С2",VS1,'IF(B6>0,\'Ввод\'!B15+(\'Решение\'!F8-\'Решение\'!F7)/B6,"—")',"pct2","Доля ручного разбора С2 при равных NPV вариантов С1 и С2."),
       (12,"Резерв трудозатрат",MAXEXTRA,'IF(\'Смета\'!B7>0,\'Решение\'!F8/\'Смета\'!B7,"—")',"dec","Человеко-дни разработчика ядра без сдвига срока до NPV = 0.")]:
        cell(a,row,0,name,"txt")
        cell(a,row,1,v,kind,"sum" if row in [8,9,10] else "raw",f)
        a.merge_range(row-1,2,row-1,6,explain,note)
        a.set_row(row-1,30)
    bandrow(a,14,7,"NPV С2  ·  объём карточек в месяц по вертикали, доля дополнительного разбора по горизонтали")
    cell(a,16,0,"Строк в месяц","txt","sum")
    for c,v in enumerate([.1,.2,.25,.35,.4,.5],1):cell(a,16,c,v,"pct","input")
    valid(a,"B16:G16",0,1)
    for row,n in enumerate([1000,1200,1500,1600,1800,2100],17):
        cell(a,row,0,n,"int","input")
        for c,v in enumerate([.1,.2,.25,.35,.4,.5],1):
            value=compute(2,factor=n/PARAM["volume"],manual=v)["npv"]
            formula=f"'Решение'!F8+($A{row}-'Ввод'!B7)*B7-({col(c)}$16-'Ввод'!B15)*B6*$A{row}/'Ввод'!B7"
            cell(a,row,c,value,"num","raw",formula)
    valid(a,"A17:A22",1,10**8,True)
    for sign,color,fg in [("<","#FBEAE8",RED),(">=","#E1F2EC",TEAL)]:
        a.conditional_format("B17:G22",{"type":"cell","criteria":sign,"value":0,"format":style(bg_color=color,font_color=fg)})
    bandrow(a,24,7,"Ноль указывает на равенство приведённой экономии и затрат. Прочерк означает, что обычный порог не определяется при введённых параметрах. Отрицательные суммы заключены в скобки.",note,37)
    bandrow(a,26,7,"Проверка оплаты исходной отчётности")
    a.merge_range("A27:C27","NPV без прежних затрат на сводки, тыс. руб.",fmtc("txt"))
    cell(a,27,3,compute(params={"oldreport":0})["npv"],"num","sum",
         "'Решение'!F8-B5*'Ввод'!B8*'Ввод'!B16*'Ввод'!B9*'Ввод'!B22/1000")
    a.merge_range("E27:G27","Новые сводки по-прежнему нужны.",note)
    a.merge_range("A28:C28","Прежнее время на комплект при NPV = 0, ч",fmtc("txt"))
    cell(a,28,3,-compute(params={"oldreport":0})["npv"]/(qpv*PARAM["sets"]*PARAM["hour"]/1000),"dec","sum",
         """IF(B5*'Ввод'!B22>0,-D27/(B5*'Ввод'!B8*'Ввод'!B9*'Ввод'!B22/1000),"—")""")
    a.merge_range("E28:G28","Остальные параметры не меняются.",note)
    a.set_row(26,29)
    a.set_row(27,29)

if __name__=="__main__":
    inputs()
    budget()
    scenarios()
    flow()
    agents()
    threshold()
    years()
    summary()
    W.close()
    print(XLSX.name)
