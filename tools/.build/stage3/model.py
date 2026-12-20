"""Базовый расчёт ТЭО. Денежная единица — тысяча рублей, кроме цены операции и часовой ставки."""
from pathlib import Path
import csv
import json
import math

ROOT=Path(__file__).resolve().parents[3]
ST=ROOT/"Stage 3"
CALC=ST/"Расчёты"
CHECK=ST/"Проверка"
CHART=ST/"Диаграммы"
CODE=ROOT/"tools"/".build"/"stage3"
BASE="ИУС_Дьяченко_Этап3"
XLSX=CALC/"ТЭО_Вариант20.xlsx"
AGENT=json.loads((CHECK/"decisions.json").read_text(encoding="utf-8"))
EXTRA=AGENT["extra"]["proposals"]
REVIEW=EXTRA["actions"]["review"]/EXTRA["n"]
AV=AGENT["stage2"]["proposals"]
# Имя величины, ключ, единица, исходное допущение, источник для проверки.
INPUTS=[
 ("Ставка дисконтирования","discount","доля в год",.15,"Учебный пример 1_5, слайд 22. Заменить ставкой заказчика."),
 ("Строки каталога","volume","строк/мес.",1800,"Владелец каталога. Журнал входящих строк, включая отклонённые."),
 ("Комплекты T2–T4","sets","компл./мес.",12,"Администратор. Сосчитать запросы трёх сводок за разные периоды."),
 ("Цена оплачиваемого часа","hour","руб./ч",1200,"Руководитель сервиса. Сверить договор на почасовую работу."),
 ("Строка в исходном процессе","oldtime","мин/стр.",6,"Хронометраж полной ручной проверки."),
 ("Обычная проверка С1","check1","мин/стр.",3,"Проверить хронометражем, включая решение человека."),
 ("Обычная проверка С2","check2","мин/стр.",1.5,"Проверить хронометражем, включая решение человека."),
 ("Дополнительный разбор","extra","мин/случай",4,"Доплата времени сверх обычной проверки. Контроль по таймеру."),
 ("Доля сложных строк С1","review1","доля",.10,"Гипотеза. Измерить на потоке после внедрения правил."),
 ("Доля сложных строк С2","review2","доля",.25,"Гипотеза. Тестовые 24 строки не представляют рабочий поток."),
 ("Ручные три сводки","oldreport","ч/компл.",4,"Администратор. От выгрузки до проверки трёх сводок."),
 ("Сводки после внедрения","newreport","ч/компл.",.5,"Администратор. Включены выбор периода и сверка итогов."),
 ("Успешные подборки","requests","шт./мес.",1200000,"Ответственный за эксплуатацию. Счётчик корректных ответов."),
 ("Доля общих расходов на подбор","allocation","доля",.5,"Проверить по времени CPU и долям хранения. Проектная аллокация."),
 ("Рабочие дни в неделе","days","дн.",5,"Проектный календарь. Горизонт — 36 месяцев."),
 ("Доля объёма в пилоте","pilot","доля",.5,"Два месяца после подготовки, затем весь поток."),
 ("Оплачиваемая доля экономии","paid","доля",1.0,"Доля высвобождённых часов, которая уменьшает платежи."),
 ("Выход и перенос данных","exit","тыс. руб.",60,"Архив и проверка переноса в месяце 36. По смете владельца данных."),
]
PARAM={key:x for _,key,unit,x,note in INPUTS}
# Разработка С1 / С2, внедрение в каждой альтернативе. Ставки в тыс. руб./день.
PEOPLE=[
 ("Системный аналитик",15,14,12,3,"Спецификация, приёмка и координация"),
 ("Разработчик ядра",19,28,23,4,"Каталог, отбор, события и отчёты"),
 ("Инженер данных и ML",20,17,17,3,"Срез, модель и проверка качества"),
 ("Разработчик интерфейса",16,13,9,2,"Кабинеты игрока и администратора"),
 ("Инженер по качеству",13,16,15,6,"Сценарии, нагрузка и отказы"),
 ("Инженер эксплуатации",18,7,8,4,"Среды, мониторинг и откат"),
 ("Администратор каталога",10,2,3,5,"Сверка данных, обучение и пилот"),
]
START=[
 ("Временный стенд",45,45,"Ресурсы до запуска и нагрузочная проверка"),
 ("Подготовка начальной выгрузки",60,60,"Дополнительная разметка и очистка данных"),
 ("Замещение на время обучения",36,36,"30 часов замещения по базовой ставке"),
 ("Пробный перенос и копия",22,22,"Хранение второй копии и сверка"),
 ("Помощник разработки",0,26,"С2. Лимит на лицензии и вызовы при разработке"),
]
OPEX=[
 ("Вычисления, БД, сеть, копии",23,23,"Дополнительные ресурсы на общей площадке"),
 ("Поддержка пользователей и системы",12,12,"Дежурство и разбор инцидентов"),
 ("Проверка данных и дрейфа",6,6,"Контроль входов и результатов ранжирования"),
 ("Переобучение и контроль Q1–Q2",6,6,"Пакетный пересчёт и проверка снимков"),
 ("Метрики, журналы и трассы",5,5,"Общее наблюдение за сервисом"),
 ("Экспертная приёмка выпусков",5,5,"Проверка изменений техническим специалистом"),
 ("Плановые доработки",6,6,"Актуализация правил, интерфейса и спецификации"),
 ("Изоляция агента, harness и MCP",0,4,"Управляющая программа и отдельная среда"),
 ("Аудит инструментов",0,3,"Хранение и анализ событий агента"),
 ("Вторая проверка выборки",0,4,"Дополнительный контроль решений агента"),
 ("Платные вызовы сторонних моделей",0,0,"В эксплуатации обе модели выполняются локально"),
]
# Длительности этапов в неделях. Этапы последовательны, роли внутри этапов работают параллельно.
PHASES=[
 ("Границы и спецификация",2,2,"База затрат, правила приёмки и права"),
 ("Данные и импорт",3,2,"W01–W02. Справочник и сверка карточек"),
 ("Ядро, модель и интерфейс",5,4,"W03–W09. Оценки, отбор и показ"),
 ("Отчёты, интеграция и испытания",4,2,"W10–W11. Сводки, отказы и нагрузка"),
 ("Подготовка пилота",2,2,"Обучение, проверка копий, репетиция отката"),
]
NAMES=["С0. Общий рейтинг","С1. Классическая разработка","С2. SDD и агент"]
SCENARIOS=[
 ("С2. Базовые условия",{}),
 ("Объём ниже на 30%",{"factor":.70}),
 ("Ручной разбор как в тесте",{"manual":REVIEW}),
 ("Дополнительно два месяца",{"delay":2}),
 ("Повторная работа, 10 дней ядра",{"redo":10}),
 ("Оплата труда фиксирована",{"paid":0.0}),
 ("Меньше строк и больше разбора",{"factor":.70,"manual":REVIEW}),
]

def compute(s=2, *, factor=1., manual=None, delay=0, redo=0, paid=None, params=None):
    a=PARAM| (params or {})
    isnew=s>0
    weeks=sum(p[s] for p in PHASES) if isnew else 0
    days=sum(r[1+s]+r[4] for r in PEOPLE) if isnew else 0
    labor=sum(r[1]*(r[s+1]+r[4]) for r in PEOPLE) if isnew else 0
    setup=sum(r[s] for r in START) if isnew else 0
    invest=labor+setup+redo*PEOPLE[1][1]
    fixed=sum(r[s] for r in OPEX) if isnew else 0
    first=math.ceil(weeks/4)+1+delay
    fraction=paid if paid is not None else a["paid"]
    volume=a["volume"]*factor
    share=(manual if manual is not None else a["review"+str(s)]) if isnew else 0.
    duration=a["check"+str(s)]+a["extra"]*share if isnew else a["oldtime"]
    oldcards=volume*a["oldtime"]*a["hour"]/60000
    oldreps=a["sets"]*a["oldreport"]*a["hour"]/1000
    old=oldcards+oldreps
    cards=volume*duration*a["hour"]/60000
    reports=a["sets"]*a["newreport"]*a["hour"]/1000 if isnew else oldreps
    variable=cards+reports
    unit=duration*a["hour"]/60+sum(v[s] for v in OPEX[7:])*1000/volume if isnew else a["oldtime"]*a["hour"]/60
    feed=sum(r[s] for r in OPEX[:7])*a["allocation"]*1000/a["requests"] if isnew else 0
    cumulative=discounted=0.
    flows=[]
    for month in range(37):
        active=bool(isnew and month>=first)
        q=(a["pilot"] if month<first+2 else 1.) if active else 0.
        avoided=q*old
        carried=old*(1-q) if month else 0.
        init=invest if month==0 else 0.
        op=fixed*int(active)
        wages=q*variable
        sunk=(old-variable)*q*(1-fraction)
        exit_cost=a["exit"] if isnew and month==36 else 0.
        cost=init+op+wages+sunk+exit_cost
        net=avoided-cost
        pv=net/(1+a["discount"])**(month/12)
        cumulative+=net
        discounted+=pv
        flows.append(dict(m=month,q=q,avoided=avoided,init=init,fixed=op,cards=q*cards,reports=q*reports,
                          sunk=sunk,exit=exit_cost,tco=cost,carried=carried,allcost=cost+carried,
                          net=net,cum=cumulative,pv=pv,dcum=discounted))
    def total(part):
        return {k:sum(r[k] for r in part) for k in flows[0]}
    whole=total(flows)
    by_year=[total([flows[0]])]+[total(flows[1+m:13+m]) for m in range(0,36,12)]
    def recovery(col):
        if not invest:return None
        return next((i for i in range(1,37) if min(r[col] for r in flows[i:])>=-1e-8),None)
    return dict(s=s,days=days,weeks=weeks,labor=labor,setup=setup,invest=invest,first=first,fixed=fixed,old=old,
                oldcards=oldcards,oldreps=oldreps,minutes=duration,cards=cards,reports=reports,variable=variable,
                unit=unit,feed=feed,share=share,volume=volume,paid=fraction,flows=flows,years=by_year,total=whole,
                saving=old-variable-fixed,npv=discounted,roi=cumulative/whole["tco"] if isnew else None,
                payback=recovery("cum"),dpay=recovery("dcum"))

RES=[compute(i) for i in range(3)]
ZERO,ONE,TWO=RES
SENS=[compute(2,**case) for name,case in SCENARIOS]

def boundary(name,high=1.0,goal=0.0):
    f0,f1=(compute(**{name:v})["npv"] for v in (0.0 if name!="factor" else .1,high))
    lo=0.0 if name!="factor" else .1
    return lo+(goal-f0)*(high-lo)/(f1-f0)

LIMIT=boundary("manual")
MINVOL=boundary("factor")*PARAM["volume"]
MINPAID=boundary("paid")
VS1=boundary("manual",goal=ONE["npv"])
MAXEXTRA=TWO["npv"]/PEOPLE[1][1]

def fmt(x,d=1):
    if x is None:return "за горизонтом"
    if -1e-8<x<1e-8:x=0
    return f"{x:,.{d}f}".replace(",","\u00a0").replace(".",",").replace("-","−")

def pct(x,d=1):
    return fmt(x*100,d)+"%"

def emit():
    CALC.mkdir(exist_ok=True)
    with (CALC/"Потоки.csv").open("w",encoding="utf-8-sig",newline="") as f:
        w=csv.writer(f,delimiter=";",lineterminator="\n")
        w.writerow(["Вариант","Месяц","Доля перехода","Избежали затрат","Ввод","Постоянные","Каталог","Отчёты",
                    "Сохранившаяся оплата","Выход","TCO проекта","Прежняя часть","Полные расходы","Поток","Накоплено",
                    "Дисконтированный поток","Накоплено с дисконтом"])
        for r in RES:
            for line in r["flows"]:
                w.writerow(["С"+str(r["s"]),line["m"]]+[f"{v:.8f}".replace(".",",") for k,v in line.items() if k!="m"])
    print([(r["days"],r["invest"],r["old"],r["variable"],r["fixed"],r["unit"],r["feed"],r["total"]["tco"],r["total"]["allcost"],
            r["total"]["net"],r["roi"],r["npv"],r["payback"],r["dpay"]) for r in RES])
    print("Пороги",LIMIT,MINVOL,MINPAID,VS1,MAXEXTRA)
    print([(r["npv"],r["roi"],r["payback"]) for r in SENS])

if __name__=="__main__":emit()
