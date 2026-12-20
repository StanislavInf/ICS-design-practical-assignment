from pathlib import Path
import sys
import xml.etree.ElementTree as ET, subprocess, html, json, math, textwrap
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sdd import BUILD, DIAGRAMS, SOURCES

SVG = DIAGRAMS / 'SVG'
PNG = DIAGRAMS / 'PNG'
root=ET.Element('mxfile',host='app.diagrams.net')
models={}
for folder in (SOURCES, SVG, PNG):
 folder.mkdir(parents=True, exist_ok=True)
def begin(key,name,w,h,kind='activity'):
 global m,svg,xml,K
 K=key
 m=models[key]=dict(name=name,type=kind,nodes={},edges=[])
 sheet=ET.SubElement(root,'diagram',name=key+' • '+name,id=key)
 xml=ET.SubElement(ET.SubElement(sheet,'mxGraphModel',pageWidth=str(w),pageHeight=str(h),page='1',grid='1',gridSize='10'),'root')
 ET.SubElement(xml,'mxCell',id='0');ET.SubElement(xml,'mxCell',id='1',parent='0')
 svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}"><rect width="100%" height="100%" fill="white"/>']
def txt(x,y,t,size=20,col='#173750',bold=False):
 lines=t.split('|')
 for i,line in enumerate(lines):
  yy=y+size*.34+(i-(len(lines)-1)/2)*size*1.19
  svg.append(f'<text x="{x}" y="{yy}" text-anchor="middle" fill="{col}" font-size="{size}" font-family="Liberation Sans" font-weight="{700 if bold else 400}">{html.escape(line)}</text>')
def n(i,x,y,t='',w=360,h=66,k='action',size=20):
 m['nodes'][i]=dict(type=k,label=t.replace('|',' '),x=x,y=y,w=w,h=h)
 fg='#38546a';bg='#ffffff';ink='#112e40';style='rounded=1;arcSize=24;'
 if k=='decision' or k=='merge':style='rhombus;';bg='#fff1d5';fg='#986423'
 if k in ('start','end','use'):style='ellipse;'
 if k=='actor':style='shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;whiteSpace=nowrap;';bg='#ffffff'
 if k=='box':style='rounded=0;';bg='#ffffff'
 if k=='note':style='rounded=0;spacing=0;';bg='#ffffff';fg='none'
 if k=='green':bg='#e2f4ef';fg='#197469'
 if k=='start':bg=fg
 if k=='end':bg='#ffffff'
 if k=='end':style='shape=endState;'
 if k=='label':style='text;fontStyle=1;';fg='none';bg='none'
 if k=='band':style='rounded=0;';fg='#8b9eac';bg='#eff5f8' if i.endswith('1') else '#f9fbfc'
 if k=='head':style='rounded=0;fontStyle=1;';fg='#8b9eac';bg='#dbe8ef'
 a=x-w/2;b=y-h/2
 c=ET.SubElement(xml,'mxCell',id=i,parent='1',vertex='1',value=t.replace('|','\n'),style=style+('' if k=='actor' else 'whiteSpace=wrap;')+f'fontFamily=Liberation Sans;spacing=0;strokeWidth=2;fillColor={bg};strokeColor={fg};fontSize={size};fontColor={ink};')
 ET.SubElement(c,'mxGeometry',x=str(a),y=str(b),width=str(w),height=str(h),**{'as':'geometry'})
 fmt=f'fill="{bg}" stroke="{fg}" stroke-width="2.2"'
 if k in ('decision','merge'):svg.append(f'<polygon points="{x},{b} {x+w/2},{y} {x},{y+h/2} {a},{y}" {fmt}/>')
 elif k in ('start','end','use'):
  svg.append(f'<ellipse cx="{x}" cy="{y}" rx="{w/2}" ry="{h/2}" {fmt}/>')
  if k=='end':svg.append(f'<circle cx="{x}" cy="{y}" r="9" fill="{fg}"/>')
 elif k=='actor':
  svg.append(f'<circle cx="{x}" cy="{y-32}" r="14" {fmt}/><path d="M{x} {y-18}v40 l-24 25 m24 -25 l24 25 M{x-32} {y-6}h64" stroke="{fg}" stroke-width="3" fill="none"/>')
  y+=75
 else:svg.append(f'<rect x="{a}" y="{b}" width="{w}" height="{h}" rx="{0 if k in ["box","band","head","note"] else 14}" {fmt}/>')
 txt(x,y,t,size,ink,k in ['label','head'])
def edge(a,b,g='',p=None,side='BT',via=[],arrow=True):
 ns=m['nodes'];m['edges'].append([a,b,g])
 def loc(i,s):
  o=ns[i];dx,dy={'B':(0,1),'T':(0,-1),'L':(-1,0),'R':(1,0)}[s]
  return (o['x']+dx*o['w']/2,o['y']+dy*o['h']/2),((dx+1)/2,(dy+1)/2)
 start,(sx,sy)=loc(a,side[0]);end,(ex,ey)=loc(b,side[1])
 q=[start]+via+[end]
 c=ET.SubElement(xml,'mxCell',id='flow'+str(len(m['edges'])),edge='1',parent='1',source=a,target=b,style=f'exitX={sx};exitY={sy};entryX={ex};entryY={ey};strokeWidth=2;strokeColor=#466378;endArrow='+('open;dashed=1' if arrow=='open' else 'block' if arrow else 'none')+';')
 geom=ET.SubElement(c,'mxGeometry',relative='1',**{'as':'geometry'})
 if via:
  ar=ET.SubElement(geom,'Array',**{'as':'points'})
  for x,y in via: ET.SubElement(ar,'mxPoint',x=str(x),y=str(y))
 dash=' stroke-dasharray="10 7"' if arrow=='open' else ''
 svg.append('<polyline points="'+' '.join(f'{x},{y}' for x,y in q)+'" fill="none" stroke="#466378" stroke-width="2.3"'+dash+'/>')
 if arrow:
  x,y=end;v,u=q[-2];ang=math.degrees(math.atan2(y-u,x-v))
  if arrow=='open':svg.append(f'<path transform="translate({x} {y}) rotate({ang})" d="M-16 -8 L0 0 L-16 8" stroke="#36566c" stroke-width="2.8" fill="none"/>')
  else:svg.append(f'<path transform="translate({x} {y}) rotate({ang})" d="M0 0 L-12 -5 L-12 5Z" fill="#466378"/>')
 if g:n('guard'+str(len(m['edges'])),*p,g,max(len(g)*11+8,58),29,'label',20)
def stop():
 (SVG/(K+'.svg')).write_text(''.join(svg)+'</svg>', encoding='utf-8')
def start(x=450,y=22):n('start',x,y,'',22,22,'start')
def end(x,y,i='end'):n(i,x,y,'',30,30,'end')
def dec(i,x,y):n(i,x,y,'',52,42,'decision')
def merge(i,x,y):n(i,x,y,'',44,36,'merge')
def chain(*ids):
 for a,b in zip(ids,ids[1:]):edge(a,b)
# Роли и варианты использования игрового сервиса.
begin('UC','Варианты использования',1110,790,'usecase')
n('boundary',532,393,'',744,770,'box')
n('title',532,53,'Рекомендательная система видеоигр',683,49,'label',30)
n('player',75,275,'Игрок',66,96,'actor',26)
n('admin',1002,275,'Администратор',66,96,'actor',21)
pairs=[('Получить подборку|для своих платформ','Импортировать|издания и отзывы'),('Открыть карточку|игры','Изменить каталог|изданий'),('Оценить издание|игры','Сформировать|отчёт за период')]
for j,(l,r) in enumerate(pairs):
 y=148+j*144
 lp='UC'+str(j+1);ra='UC'+str(j+4)
 n(lp,350,y,l,322,108,'use',24);n(ra,714,y,r,325,108,'use',24)
 edge('player',lp,side='RL',arrow=False);edge('admin',ra,side='LR',arrow=False,via=[(916,321)] if j==2 else [])
n('Review',350,685,'Добавить текст|отзыва',322,108,'use',24)
n('Period',714,685,'Выбрать вид отчёта|и период',331,108,'use',24)
edge('Review','UC3','«extend»',(261,545),'TB',arrow='open')
edge('UC6','Period','«include»',(804,545),'BT',arrow='open')
n('extnote',256,581,'[есть текст]',165,34,'label',21)
stop()
def source(key,body):
 (SOURCES/(key+'.puml')).write_text('@startuml\nskinparam shadowing false\n'+body.strip()+'\n@enduml\n', encoding='utf-8')
source('UC',"""left to right direction
actor "Игрок" as P
actor "Администратор" as A
rectangle "Рекомендательная система видеоигр" {
 usecase "Получить подборку для своих платформ" as UC1
 usecase "Открыть карточку игры" as UC2
 usecase "Оценить издание игры" as UC3
 usecase "Импортировать издания и отзывы" as UC4
 usecase "Изменить каталог изданий" as UC5
 usecase "Сформировать отчёт за период" as UC6
 usecase "Добавить текст отзыва" as Review
 usecase "Выбрать вид отчёта и период" as Period
}
P -- UC1
P -- UC2
P -- UC3
UC4 -- A
UC5 -- A
UC6 -- A
Review ..> UC3 : <<extend>> [есть текст]
UC6 ..> Period : <<include>>""")
def lanes(key,title,H,actors,cut=450):
 begin(key,title,900,H)
 m['partitions']=[]
 for idx,(left,right,actor) in enumerate([(3,cut,actors[0]),(cut,897,actors[1])]):
  n('band'+str(idx),(left+right)/2,H/2,'',right-left,H-6,'band')
  n('head'+str(idx),(left+right)/2,27,actor,right-left,48,'head',25)
  m['partitions'].append({'title':actor,'left':left,'right':right})
def act(code,x,y,s,w=354,h=68,hi=False):
 n(code,x,y,code+'   '+s,w,h,'green' if hi else 'action',23)
def finish():
 for ident,v in m['nodes'].items():
  if v['type'] in ('label','head','band'): continue
  for j,lane in enumerate(m['partitions']):
   if lane['left']<=v['x']<lane['right']:
    v['partition']=j
    assert v['x']-v['w']/2>=lane['left'] and v['x']+v['w']/2<=lane['right'],ident
 stop()
lanes('D1','Выбор по общему рейтингу • AS-IS',700,['Игрок','Игровой сервис'])
start(232,85);act('S1',232,156,'Открыть главную',340,60)
act('S2',650,156,'Показать общий рейтинг',366,60)
merge('m',232,249)
act('S3',232,335,'Выбрать игру из списка',352)
act('S4',650,335,'Открыть карточку|с отзывами и оценками',360,76)
act('S5',232,442,'Проверить платформу|и свои прошлые оценки',354,76)
dec('d',232,538)
act('S6',232,613,'Выбрать подходящую игру',343,56,True)
end(232,667)
edge('start','S1');edge('S1','S2',side='RL')
edge('S2','m',side='BR',via=[(650,249)])
chain('m','S3');edge('S3','S4',side='RL');edge('S4','S5',side='BR',via=[(650,442)])
edge('S5','d')
edge('d','S6','[подходит]',(331,566))
edge('d','m','[искать ещё]',(125,279),'LL',[(26,538),(26,249)])
end(413,538,'quit');edge('d','quit','[выйти]',(341,518),'RL');edge('S6','end')
finish()
lanes('D2','Подбор и оценка • TO-BE',1204,['Игрок','Игровой сервис'])
start(219,87)
act('U1',219,165,'Выбрать платформы|и запросить подборку',376,76)
act('A1',670,165,'Получить платформы|и историю оценок',369,76)
dec('h',670,249)
act('U9',219,292,'Получить сообщение|«История недоступна»',380,78)
# Сообщение видит игрок.

end(219,369,'retry')
act('A0',670,350,'Сформировать список|игр по схеме D3',367,75,True)
dec('c',670,437)
act('U2',219,437,'Увидеть сообщение|«Нет подходящих игр»',367,75)
end(219,510,'empty')
act('A7',670,555,'Показать подборку|и учесть показы игр',379,75)
dec('v',219,555);end(115,639,'leave')
act('U3',303,660,'Выбрать игру',248,60)
act('A8',670,660,'Открыть карточку|с рейтингом и отзывами',369,76)
dec('rate',303,767);end(100,767,'skip')
act('R1',303,870,'Отправить балл|и отзыв по желанию',279,76)
act('R2',670,870,'Проверить издание|и диапазон оценки',369,76)
dec('ok',670,970)
act('U4',219,1050,'Получить сообщение|об ошибке ввода',372,76)
act('R3',670,1050,'Сохранить оценку и отзыв,|обновить профиль',373,76,True)
end(219,1150,'err');end(670,1150)
edge('start','U1');edge('U1','A1',side='RL');edge('A1','h')
edge('h','U9','[ошибка чтения]',(337,228),'LT',[(219,249)])
edge('U9','retry')
edge('h','A0','[успех]',(737,289));edge('A0','c')
edge('c','U2','[пусто]',(527,417),'LR')
edge('U2','empty');edge('c','A7','[есть игры]',(757,491))
edge('A7','v',side='LR')
edge('v','leave','[выйти]',(113,536),'LT',[(115,555)])
edge('v','U3','[к игре]',(353,580),'BT',[(219,610),(303,610)])
edge('U3','A8',side='RL');edge('A8','rate',side='BR',via=[(670,767)])
edge('rate','skip','[без оценки]',(189,747),'LR')
edge('rate','R1','[оценить]',(375,807))
edge('R1','R2',side='RL');edge('R2','ok')
edge('ok','U4','[ошибка]',(365,949),'LT',[(219,970)])
edge('ok','R3','[верно]',(746,994))
edge('R3','end');edge('U4','err')
finish()
lanes('D3','Детализация A0 • TO-BE',1070,['ИУС. Правила подбора','ИУС. Персонализация'],455)
start(230,87)
act('A2',230,172,'Отобрать по платформе,|исключить оценённые игры,|объединить издания',389,98)
dec('n',230,287)
act('B0',679,287,'Пропустить ранжирование|и вернуть пустой список',365,75)
end(679,367,'empty')
dec('h',230,415)
act('A3',679,479,'Сопоставить оценки игроков|и рассчитать баллы игр',410,77)
dec('r',679,595)
merge('m',230,681)
act('A4',230,782,'Упорядочить по числу|оценивших за всё время.|Записать причину выбора',393,98)
act('A5',679,782,'Упорядочить по баллу.|При равенстве учесть|популярность',367,98)
merge('out',230,888)
act('A6',230,963,'Выбрать до 10 игр,|подготовить пояснения',385,72,True)
end(230,1036)
chain('start','A2','n')
edge('n','B0','[нет игр]',(373,266),'RL');edge('B0','empty')
edge('n','h','[есть игры]',(323,351))
edge('h','A3','[есть профиль]',(352,394),'RT',[(679,415)])
edge('h','m','[нет профиля]',(131,530))
edge('A3','r')
edge('r','m','[нет баллов]',(354,654),'LR',[(598,595),(598,681)])
edge('r','A5','[баллы получены]',(779,706))
edge('m','A4');edge('A4','out')
edge('A5','out',side='BR',via=[(679,888)])
chain('out','A6','end')
finish()
lanes('D4','Каталог и отчёты • TO-BE',1030,['Администратор','Игровой сервис'])
start(220,85);dec('a',220,157)
act('C1',277,262,'Проверить импорт|или изменить издание',318,76)
act('C2',670,262,'Проверить товар, издание,|платформу и отзывы',385,76)
dec('b',670,360)
act('C4',282,449,'Проверить причину|отклонения записи',316,76)
act('C3',670,449,'Обновить каталог, принять|связанные отзывы',385,75,True)
end(282,528,'bad');end(670,528,'saved')
act('T1',278,615,'Задать вид отчёта|и период',323,75)
dec('t',670,615)
act('T2',670,745,'Подсчитать игроков|по платформам',307,69)
act('T3',670,865,'Рассчитать число оценок|и средний балл по играм',310,74)
act('T4',670,985,'Подсчитать показы игр',310,65)
merge('result',365,865)
act('V1',161,865,'Просмотреть|отчёт',216,76)
end(161,974,'done')
edge('start','a')
edge('a','C1','[каталог]',(350,138),'RT',[(277,157)])
edge('a','T1','[отчёт]',(89,137),'LL',[(38,157),(38,615)])
edge('C1','C2',side='RL');edge('C2','b');edge('b','C4','[ошибка]',(531,337),'LT',[(282,360)])
edge('b','C3','[верно]',(733,399));edge('C4','bad');edge('C3','saved')
edge('T1','t',side='RL')
edge('t','T2','[аудитория]',(741,669))
edge('t','T3','[оценки]',(765,794),'RT',[(841,615),(841,810),(670,810)])
edge('t','T4','[показы]',(782,920),'TT',[(670,569),(868,569),(868,939),(670,939)])
edge('T2','result',side='LT',via=[(365,745)])
edge('T3','result',side='LR')
edge('T4','result',side='LB',via=[(365,985)])
edge('result','V1',side='LR');edge('V1','done')
finish()
ET.ElementTree(root).write(SOURCES/'games.drawio',encoding='utf-8',xml_declaration=True)
(BUILD/'model.json').write_text(json.dumps(models,ensure_ascii=False,indent=2), encoding='utf-8')
# Экспорт семантики UML отдельно от представления диаграмм.
X='http://www.omg.org/spec/XMI/20131001'
U='http://www.omg.org/spec/UML/20161101'
ET.register_namespace('uml',U);ET.register_namespace('xmi',X)
uid='{'+X+'}id';typ='{'+X+'}type'
model=ET.Element('{'+U+'}Model',{uid:'games','name':'Подбор видеоигр'})
def add(o,tag,t,i,**kw):return ET.SubElement(o,tag,{uid:i,typ:'uml:'+t,**kw})
for key,g in models.items():
 if g['type']=='activity':
  z=add(model,'packagedElement','Activity',key,name=g['name'])
  for lid,lane in enumerate(g.get('partitions',[])):
   members=' '.join(key+'_'+i for i,v in g['nodes'].items() if v.get('partition')==lid)
   add(z,'group','ActivityPartition',key+'_lane'+str(lid),name=lane['title'],node=members)
  for i,v in g['nodes'].items():
   if v['type'] in ('band','head','label'):continue
   tp=dict(start='InitialNode',end='ActivityFinalNode',decision='DecisionNode',merge='MergeNode').get(v['type'],'OpaqueAction')
   params={'inPartition':key+'_lane'+str(v['partition'])}
   if i=='A0':tp='CallBehaviorAction';params['behavior']='D3'
   add(z,'node',tp,key+'_'+i,name=v['label'] or i,**params)
  for j,(a,b,label) in enumerate(g['edges']):
   f=key+'_f'+str(j)
   line=add(z,'edge','ControlFlow',f,source=key+'_'+a,target=key+'_'+b)
   if label:add(line,'guard','OpaqueExpression',f+'g',name=label.strip('[]'));ET.SubElement(line[0],'body').text=label.strip('[]')
 if g['type']=='usecase':
  uc={}
  for i,v in g['nodes'].items():
   if v['type'] in ['actor','use']:uc[i]=add(model,'packagedElement','Actor' if v['type']=='actor' else 'UseCase',i,name=v['label'])
  for j,(a,b,_) in enumerate(g['edges']):
   if a=='Review':
    add(uc[b],'extensionPoint','ExtensionPoint','ep_review',name='При добавлении текста')
    ex=add(uc[a],'extend','Extend','ext1',extendedCase=b,extensionLocation='ep_review')
    add(ex,'condition','Constraint','reviewCond',name='есть текст')
    cond=add(ex[0],'specification','OpaqueExpression','reviewExpr')
    ET.SubElement(cond,'body').text='есть текст'
    continue
   if b=='Period':
    add(uc[a],'include','Include','include1',addition=b)
    continue
   i='assoc'+str(j)
   rel=add(model,'packagedElement','Association',i,memberEnd=i+'a '+i+'b')
   for ending,tar in [('a',a),('b',b)]:add(rel,'ownedEnd','Property',i+ending,type=tar,association=i)
ET.indent(model)
ET.ElementTree(model).write(SOURCES/'games.xmi',encoding='utf-8',xml_declaration=True)

for key in models:
 subprocess.run(['inkscape',str(SVG/(key+'.svg')),'--export-width=1900','--export-filename='+str(PNG/(key+'.png'))],check=True,stderr=subprocess.DEVNULL)

# Второе текстовое представление. Метки действий и исполнители берутся из модели.
flows={
'D1':'''@0
start
:S1
:S2
@0
repeat
:S3
:S4
:S5
repeat while (Посмотреть другую игру?) is (да) not (нет)
if (Игра подходит?) then (да)
:S6
stop
else (выйти)
stop
endif''',
'D2':'''@0
start
:U1
:A1
if (История прочитана?) then (нет)
:U9
stop
else (да)
:A0
endif
if (Список пуст?) then (да)
:U2
stop
else (нет)
:A7
endif
@0
if (Открыть игру?) then (нет)
stop
else (да)
:U3
:A8
endif
@0
if (Поставить оценку?) then (нет)
stop
else (да)
:R1
:R2
endif
if (Ввод верен?) then (да)
:R3
stop
else (нет)
:U4
stop
endif''',
'D3':'''@0
start
:A2
if (Есть допустимые игры?) then (нет)
:B0
stop
else (да)
@0
if (Есть профиль?) then (да)
:A3
if (Баллы получены?) then (да)
:A5
else (сбой или нет соседей)
:A4
endif
else (нет)
:A4
endif
:A6
stop
endif''',
'D4':'''@0
start
if (Выбрано действие с каталогом?) then (да)
:C1
:C2
if (Данные верны?) then (да)
:C3
stop
else (нет)
:C4
stop
endif
else (отчёт)
:T1
@1
if (Аудитория платформ?) then (да)
:T2
elseif (Оценки игр?) then (да)
:T3
else (показы)
:T4
endif
:V1
stop
endif'''}
for key,flow in flows.items():
 g=models[key]
 code=['@startuml','skinparam shadowing false','skinparam defaultFontSize 14','title '+key+'  '+g['name']]
 def lane(j):
  name='|'+g['partitions'][j]['title']+'|'
  if code[-1]!=name:code.append(name)
 for row in flow.splitlines():
  if row.startswith('@'):lane(int(row[1:]))
  elif row.startswith(':'):
   v=g['nodes'][row[1:]]
   lane(v['partition'])
   code.append(':'+v['label']+';')
  else:code.append(row)
 (SOURCES/(key+'.puml')).write_text('\n'.join(code+['@enduml','']),encoding='utf-8')
