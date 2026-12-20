"""Восемь печатных страниц с заметками докладчика и сценарием показа."""
from canvas20 import *

def run():
    notes=load(TEMP/"notes.json")
    doc=fitz.open(BASE.with_suffix(".pdf"))
    assert len(doc)==len(notes)==22
    assert [n["body"] for n in notes]==[n["body"] for n in load(CODE/"notes.json")]
    out=fitz.open()
    out.set_metadata(dict(title="Тезисы к защите. Вариант 20",author="Дьяченко С. С.",subject=TITLE))
    w,h=fitz.paper_size("a4")
    L,R=31,w-31
    toc=[]
    page=None
    def text(t,x,y,sz=11.6,col=BODY,b=False):
        t=clean(t)
        assert x+width(t,sz,b)<=R+.02 and y+sz*1.2<h-12,(t,x,y)
        paint(page,t,x,y,sz,b,col)
    def rule(y):
        page.draw_line((L,y),(R,y),color=fc(RULE),width=.7)
    def para(t,x,y,wide,sz=11.65,col=BODY,b=False,lh=1.23):
        for line in wrap(clean(t),wide,sz,b):
            text(line,x,y,sz,col,b)
            y+=sz*lh
        return y
    def top(i,main,other):
        nonlocal page
        page=out.new_page(width=w,height=h)
        toc.append([1,main,i])
        page.insert_image(fitz.Rect(L,19,L+22,41),stream=(CODE/"template"/"logo.png").read_bytes())
        text("Рекомендательная система видеоигр. Дьяченко С. С., МСМТ-253",L+31,24,8.8,INK)
        text(str(i),R-10,22,12,INK)
        text(main,L,51,18.5,INK,True)
        text(other,L,79,10.2)
        rule(99)
        rule(h-40)
        text("Проектирование информационно-управляющих систем",L,h-31,8.7,INK)
        text("Вариант 20",R-50,h-31,8.6,INK)
    def note(n,y):
        heading=n["title"] if n["i"]!=1 else "Рекомендательная система видеоигр"
        ntitle=str(n["i"])+". "+heading
        toc.append([2,ntitle,page.number+1])
        text(ntitle,L,y,13.7,INK,True)
        ww=183;hh=ww*9/16
        rect=fitz.Rect(L,y+27,L+ww,y+27+hh)
        page.show_pdf_page(rect,doc,n['i']-1)
        page.draw_rect(rect,color=fc(RULE),width=.55)
        text(f"Около {n['sec']} с" if n["sec"] else "К ответам на вопросы",L,y+140,9.5,INK,True)
        f=para(n["where"],L,y+156,ww,9.15,lh=1.16)
        sz=11.8
        while len(wrap(n["body"],R-231,sz))*sz*1.23>182:sz-=.1
        assert sz>10.75
        bottom=para(n["body"],231,y+24,R-231,sz)
        assert max(f,bottom)<=y+214,(n['i'],f-y,bottom-y)
    for i in range(7):
        batch=notes[3*i:3*i+3]
        start=sum(e['sec'] for e in notes[:3*i])
        end=start+sum(e['sec'] for e in batch)
        def stamp(s):return f'{s//60}:{s%60:02d}'
        desc=f"Ориентир по времени {stamp(start)}–{stamp(end)}. Основная часть занимает около восьми минут без демонстрации."
        if i==4:desc=f"Ориентир по времени {stamp(start)}–{stamp(end)}. Завершите основную часть выводом на слайде 15."
        if i>=5:desc="Дополнительные материалы. Выберите слайд в зависимости от вопроса преподавателя."
        title=("Доклад" if i<=4 else "Ответы на вопросы")+f". Слайды {i*3+1}–{i*3+3}"
        top(i+1,title,desc)
        for j,n in enumerate(batch):
            y=111+j*230
            if j:rule(y-11)
            note(n,y)
    top(8,"Демонстрация прототипа и расчёта","На показ потребуется около трёх минут. Подготовьте временный стенд и копию расчётной книги.")
    steps=[
        ("1. Запуск","На macOS откройте «Демо.command» в папке Stage 2. Для запуска из корня проекта в терминале используйте команду ниже. Изменения сохранятся только в памяти."),
        ("2. Подборка игрока. Слайды 3 и 4","У Алексея откройте «Порт туманов», поставьте 5 за издание для ПК и оставьте только PS5. Среди шести игр «Порта туманов» нет. У нового игрока выберите Xbox Series и снимите остальные отметки. В списке восемь игр по популярности."),
        ("3. Проверка импорта. Слайды 8 и 20","У администратора откройте VG-105. Защита остановила проверку до вызова модели. В VG-101 нажмите «Подтвердить…», затем «Вернуться». Запись осталась в очереди. Повторите действие и опубликуйте издание. Покажите в журнале три вызова инструментов и решение администратора."),
        ("4. Окупаемость. Слайды 12 и 13","В копии книги на листе «Ввод» замените 25% на 50% в B15. На листе «Решение» в F8 NPV изменится с +414,7 до –498,1 тыс. руб. Оба сценария можно также сравнить в строках 8 и 10 исходной книги."),
        ("5. Роль языковой модели","LLM можно привлечь для второго мнения администратора о релевантности. В текущем прототипе эта функция отключена. За порядок игр отвечает модель на оценках пользователей."),
        ("6. Завершение показа","Нажмите Ctrl+C в терминале. Если стенд недоступен, покажите сохранённые экраны из отчёта.")]
    y=113
    for j,(title,body) in enumerate(steps):
        text(title,L,y,13.2,INK,True)
        y=para(body,L,y+21,R-L,11.35,lh=1.223)+10
        if not j:
            text('python3 -B "Stage 2/Прототип/app.py" --temporary --open --port 0',L,y-5,10.35,INK,True)
            y+=23
    assert y<560,y
    rule(560)
    note(notes[-1],572)
    out.set_toc(toc)
    out.save(SPEECH,garbage=4,deflate=True)
    doc.close();out.close()
    print("Тезисы сверены со всеми слайдами. Конец инструкции на странице 8",round(y))
if __name__=="__main__":run()
