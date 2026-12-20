"""Векторные схемы для просмотра и печати. Запуск из корня проекта."""
from pathlib import Path
import sys
import fitz,subprocess,tempfile,io
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdd import DIAGRAMS
for nm,f in [('N','Liberation Sans'),('B','Liberation Sans:style=Bold')]:
 pdfmetrics.registerFont(TTFont(nm,subprocess.check_output(['fc-match','-f','%{file}',f],text=True)))
pages=[
 ('UC','UML Use Case','Возможности игрока и администратора','Отзыв можно добавить по желанию. Выбор вида отчёта и периода обязателен.'),
 ('D1','UML Activity   /   AS-IS','Как игрок выбирает игру сейчас','На шаге S5 игрок сам проверяет платформу и прошлые оценки.'),
 ('D2','UML Activity   /   TO-BE','Рекомендации и обратная связь','Действие A0 раскрыто на следующей схеме. Ошибка чтения истории и пустой список обработаны отдельно.'),
 ('D3','UML Activity   /   TO-BE','Как формируется подборка','Шаг A2 исключает уже оценённые игры до ранжирования. При отсутствии баллов включается популярность.'),
 ('D4','UML Activity   /   TO-BE','Каталог и отчётность','Администратор выбирает работу с каталогом или один из трёх отчётов за период.'),
]
atlas=fitz.open()
with tempfile.TemporaryDirectory() as td:
 for no,(k,kind,t,cap) in enumerate(pages,1):
  dest=Path(td)/f'{k}.pdf'
  subprocess.run(['inkscape',str(DIAGRAMS/'SVG'/(k+'.svg')),'--export-filename='+str(dest)],check=True,stderr=subprocess.DEVNULL)
  art=fitz.open(dest);r=art[0].rect
  w=985; dh=(w-76)*r.height/r.width; h=dh+158
  b=io.BytesIO()
  c=canvas.Canvas(b,pagesize=(w,h))
  c.setFillColorRGB(.02,.39,.35);c.setFont('B',16);c.drawString(38,h-34,k+'     /     '+kind)
  c.setFont('N',15);c.setFillColorRGB(.27,.36,.44);c.drawRightString(w-38,h-34,f'ВАРИАНТ 20     /     {no:02d} ИЗ 5')
  c.setFillColorRGB(.07,.18,.27);c.setFont('B',30);c.drawString(38,h-74,t)
  c.setStrokeColorRGB(.65,.76,.78); c.line(38,48,w-38,48)
  c.setFont('N',15);assert pdfmetrics.stringWidth(cap,'N',15)<w-76;c.drawString(38,23,cap)
  c.showPage();c.save()
  src=fitz.open(stream=b.getvalue(),filetype='pdf')
  atlas.insert_pdf(src)
  pg=atlas[-1];pg.show_pdf_page(fitz.Rect(38,97,w-38,97+dh),art,0)
  assert len(pg.get_drawings())>4
  src.close();art.close()
atlas.set_toc([[1,k+' · '+t,no] for no,(k,kind,t,cap) in enumerate(pages,1)])
atlas.set_metadata({'title':'Вариант 20. Диаграммы рекомендательной системы видеоигр','author':'Дьяченко С. С.'})
atlas.save(str(DIAGRAMS/'UML_Этап1.pdf'),garbage=4,deflate=True)
