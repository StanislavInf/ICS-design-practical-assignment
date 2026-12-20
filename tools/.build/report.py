"""Сборка черновика отчёта без перезаписи отредактированного документа."""
from pathlib import Path
import re
import sys
from docx import Document
from docx.shared import Pt,Cm,RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_TAB_ALIGNMENT,WD_TAB_LEADER
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdd import BUILD, ROOT, SPEC, sections, table as parse_table
doc=Document(BUILD/'title.docx')
def element(tag,**kw):
 obj=OxmlElement('w:'+tag)
 for k,v in kw.items():obj.set(qn('w:'+k),str(v))
 return obj
for k in ['Heading 1','Heading 2','Heading 3']:
 st=doc.styles[k];st.font.name='Times New Roman';st.font.size=Pt(14);st.font.color.rgb=RGBColor.from_string('000000')
def run(a,t,b=False,size=14):
 r=a.add_run(t);r.font.name='Times New Roman';r.font.size=Pt(size);r.bold=b;r.font.color.rgb=RGBColor.from_string('000000');return r
def fmt(a,after=6,before=6,indent=1.25,align=3):
 f=a.paragraph_format;f.first_line_indent=Cm(indent);f.space_after=Pt(after);f.space_before=Pt(before);f.line_spacing=1;f.alignment=align
def par(t='',bold=False,size=14,after=6,before=6,ind=1.25,align=3,new=False,keep=False,style=None):
 a=doc.add_paragraph(style=style);fmt(a,after,before,ind,align);a.paragraph_format.page_break_before=new;a.paragraph_format.keep_with_next=keep
 if t:run(a,t,bold,size)
 return a
doc.core_properties.title='Этап 1. Рекомендательная система видеоигр для игрового сервиса'
doc.core_properties.author='Дьяченко Станислав Сергеевич'
doc.core_properties.last_modified_by='Дьяченко С. С.'
doc.core_properties.subject='Проектирование информационно-управляющих систем'
doc.core_properties.comments=''
def field(a,k):a.add_run()._r.append(element('fldChar',fldCharType=k))
def instruction(a,t):
 f=element('instrText');f.set(qn('xml:space'),'preserve');f.text=t;a.add_run()._r.append(f)
sec=doc.sections[0];sec.different_first_page_header_footer=True;sec.footer_distance=Cm(.68)
foot=sec.footer.paragraphs[0];fmt(foot,0,0,0,1)
field(foot,'begin');instruction(foot,' PAGE ');field(foot,'separate');run(foot,'2',size=11);field(foot,'end')
c=doc.tables[0].cell(0,1).paragraphs
for a,t in zip(c[:3],['Федеральное государственное автономное','образовательное учреждение высшего образования','']):
 a.runs[0].text=t
doc.paragraphs[7].runs[0].text='Домашнее задание № 1'
run(doc.paragraphs[8],'Этап 1. Модель процессов и требования',True,14)
doc.paragraphs[8].alignment=1
doc.paragraphs[17].runs[0].text='Индивидуальный вариант 20'
def table(w,rows,size=11.5,pad=4,center=(0,),bold=True):
 assert sum(w)==100
 t=doc.add_table(rows=0,cols=len(w));t.autofit=False;t.alignment=1
 borders=element('tblBorders')
 for k in ['top','bottom','left','right','insideH','insideV']:borders.append(element(k,val='single',sz=5,color='000000'))
 t._tbl.tblPr.append(borders)
 for c,v in zip(t.columns,w):c.width=Cm(17.42*v/100)
 for j,row in enumerate(rows):
  assert len(row)==len(w)
  cells=t.add_row().cells
  tr=t.rows[-1]._tr.get_or_add_trPr();tr.append(element('cantSplit'))
  if j==0:tr.append(element('tblHeader'))
  for i,(c,s) in enumerate(zip(cells,row)):
   c.width=Cm(17.42*w[i]/100);c.vertical_alignment=1
   a=c.paragraphs[0];fmt(a,pad,pad,0,1 if j==0 or i in center else 0)
   if isinstance(s,list):
    for part,b,fs in s: run(a,part,b,fs)
   else:run(a,s,j==0 or (bold and i==0),size)
def fig(i,w,title,file):
 a=par(align=1,ind=0,before=3,after=0,keep=True)
 a.add_run().add_picture(str(file),width=Cm(w))
 par('Рисунок '+str(i)+' – '+title,size=12,align=1,ind=0,before=3,after=5)
def body(t,sz=13):
 par(t,size=sz,after=4,before=5)
def sub(t):
 par(t,bold=True,size=13,after=4,before=8,ind=0,align=0,keep=True)

chapters=sections()
titles=[chapters[n][0].split('. ',1)[1] for n in range(1,11)]
def part(i,new=True):
 a=par(str(i)+'. '+titles[i-1],True,14,6,4,0,0,new,True,'Heading 1')
for k in ['Heading 1','Heading 2']:
 doc.styles[k].paragraph_format.left_indent=Cm(0)
toc=[(str(i)+'. '+t,k) for i,(t,k) in enumerate(zip(titles,[2,3,4,5,6,7,8,10,11,12]),1)]
par('Оглавление',True,new=True,align=1,ind=0,after=7,before=2)
for i,(s,num) in enumerate(toc):
 a=par(align=0,ind=0,before=1,after=2)
 if i==0:
  field(a,'begin');instruction(a,r' TOC \o "1-1" \h \z ');field(a,'separate')
 a.paragraph_format.tab_stops.add_tab_stop(Cm(17.28),WD_TAB_ALIGNMENT.RIGHT,WD_TAB_LEADER.DOTS)
 run(a,s+'\t'+str(num),False,12.5)
field(a,'end')
sub('ЗАДАНИЕ')
body('Построить модель процессов игрового сервиса, обосновать выбор нотации и CASE-средства. По модели определить функции информационно-управляющей системы (ИУС), показатели процессов, требования к качеству и условия приёмки.')
sub('РЕШЕНИЕ')
def show_ears(data):
 for i,rows in enumerate([data[1:9],data[9:]]):
  if i:
   par('7. Функциональные требования и критерии приёмки (продолжение)',True,14,6,4,0,0,True,True)
  sub(['Ведение каталога, оценка и отбор игр','Ранжирование, показ и отчёты'][i])
  ready=[['Код и шаблон','Функциональное требование в нотации EARS','Критерий приёмки']]
  for e,pattern,req,ac,g,w,t in rows:
   label=[(e,True,12),('\n'+pattern.replace('Unwanted behaviour','Unwanted\nbehaviour'),False,10)]
   crit=[(ac+'. ',True,11.5),(g+' '+w+' '+t,False,11.5)]
   ready.append([label,req,crit])
  table([15,39,46],ready,11.5,4.6)
def trace(data):
 ready=[['EARS','Действия на схеме','Будущий компонент','Приёмка','Задача']]
 for eid,us,bp,loc,mod,ac,task in data[1:]:
  acts=[]
  for group in loc.split(' / '):
   d,*nodes=group.split()
   acts.append(d+' ('+', '.join(nodes)+')')
  ready.append([eid,'\n'.join(acts),mod,ac,task])
 table([13,31,28,15,13],ready,11.5,3.3,(0,3,4),False)
def show_table(n,j,rows):
 if n==1:table([24,36,40],rows,11.5,4,(),False)
 elif n==6:table([27,73],rows,11,2.5,(),False)
 elif n==7:show_ears(rows)
 elif n==8:
  for row in rows[1:]:
   row[0]=re.sub(r' \((.*?)\)$',r'\n\1',row[0])
  table([23,51,26] if j==1 else [23,36,41],rows,11.5,2.5,(),False)
 elif n==9:
  if j==1:table([22,78],rows,11.5,2.2,(),False)
  if j==2:table([10,65,25],rows,11,2.0)
  if j==3:table([22,57,21],rows,11,2.5,(0,),False)
 elif n==10:trace(rows)
 else:raise ValueError("Таблица вне структуры отчёта")
for n in range(1,11):
 part(n,n>1)
 j=0
 for b in chapters[n][1]:
  if b.startswith('### '):
   sub(b[4:])
  elif b.startswith('!['):
   name,file=b[2:].split('](')
   image=SPEC.parent / file[:-1]
   fig(n-1,{'UC':17.35,'D1':17.3,'D2':15.25,'D3':15.3,'D4':13.8}[image.stem],name,image)
  elif b.startswith('|'):
   j+=1
   show_table(n,j,parse_table(b))
  else:
   body(b,{6:12,7:12.5,8:12,9:12,10:12.5}.get(n,13))
sub('Основания работы')
body('Вариант 20 и описание задания, с. 1–3. Материалы курса ИУС — лекция 3 (слайды 9, 22–29), лекция 4 (23, 28–31, 57–60), лекция 1_2 (29–30), лекция 1_3 (9–12, 21–22, 27).',11.5)
out=ROOT / '.local' / 'build' / 'ИУС_Дьяченко_Этап1.docx'
out.parent.mkdir(exist_ok=True,parents=True)
doc.save(out)
print(out.relative_to(ROOT))
