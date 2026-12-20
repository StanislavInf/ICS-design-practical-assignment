"""Оформление по предоставленному образцу лекции НИУ ВШЭ."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
from math import hypot
from functools import lru_cache
import json,sys,os,math,re
ROOT=Path(__file__).resolve().parents[3]
CODE=Path(__file__).resolve().parent
DEST=ROOT/'Защита'
TEMP=ROOT/'.local'/'defence'
TEMP.mkdir(parents=True,exist_ok=True)
DEST.mkdir(exist_ok=True)
sys.path.insert(0,str(ROOT/'.local'/'stage2-libs'))
from pptx import Presentation
from pptx.util import Pt
from pptx.enum.shapes import MSO_SHAPE,MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR,MSO_AUTO_SIZE
from pptx.dml.color import RGBColor
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn
from PIL import Image
import pymupdf as fitz
from lxml import etree as ET

ART=ROOT/'Stage 2'/'Макеты'
TITLE="Проектирование рекомендательной системы видеоигр для игрового сервиса"
BASE=DEST/"ИУС_Дьяченко_Защита"
SPEECH=DEST/"Тезисы_доклада.pdf"
W,H=960,540
X,AREA=46.5,866.25
INK="102D69"
BODY="35465C"
RULE="D9DFE8"
PAPER="FFFFFF"
TINT="EDF2F8"
HEAD="HSE Sans"
def rgb(h):return RGBColor.from_string(h)
def fc(h):return tuple(int(h[i:i+2],16)/255 for i in (0,2,4))

with ZipFile(Path(os.environ.get("HSE_SANS_ZIP",TEMP/'HSE-Sans.zip'))) as z:
    fm={key:z.read('HSESans-'+name+'.otf') for key,name in [('R','Regular'),('B','Bold')]}
fonts={k:fitz.Font(fontbuffer=buf) for k,buf in fm.items()}
fallback={'R':fitz.Font('helv'),'B':fitz.Font('hebo')}

def width(t,s,b=False):
    return fonts['B' if b else 'R'].text_length(t,fontsize=s)

def reserve(t,s,b=False):
    return max(width(t,s,b),fallback['B' if b else 'R'].text_length(t,fontsize=s))

def wrap(t,w,s,b=False):
    result=[]
    for par in t.split('\n'):
        r=''
        for v in par.split(' '):
            if r and reserve(r+' '+v,s,b)>w*.984:
                result.append(r);r=v
            else:r=(r+' '+v).strip()
        result.append(r)
    return result

def clean(t):
    return str(t).replace('\u202f','\u00a0').replace('−','–').replace('‑','-')

def paint(page,t,x,y,s,b=False,col=BODY,w=None,align='l'):
    key='B' if b else 'R'
    t=clean(t)
    missing=[ch for ch in t if not fonts[key].has_glyph(ord(ch))]
    if missing:raise ValueError(('Нет символов',missing,t))
    offset=((w or 0)-width(t,s,b))*{'l':0,'c':.5,'r':1}[align]
    page.insert_font(fontname="HSE"+key,fontbuffer=fm[key])
    page.insert_text((x+offset,y+s*.954),t,fontsize=s,fontname="HSE"+key,color=fc(col))

def tag(shape,name,desc=None):
    shape.name=name
    if desc:shape._element.xpath('.//p:cNvPr')[0].set('descr',desc)

def num(n,ds=0):
    return f"{n:,.{ds}f}".replace(',','\u00a0').replace('.',',').replace('-','–')
def load(p):return json.loads(p.read_text())

def add_font(run,s,b,col):
    run.font.name=HEAD
    run.font.size=Pt(s)
    run.font.bold=b
    run.font.color.rgb=rgb(col)
    props=run._r.get_or_add_rPr()
    props.set('lang','ru-RU')
    for key in ['a:ea','a:cs']:
        ft=OxmlElement(key);ft.set('typeface',HEAD);props.append(ft)

def fill_frame(tf,lines,size,b,col,lh,align,center=False):
    tf.clear()
    tf.vertical_anchor=MSO_ANCHOR.MIDDLE if center else MSO_ANCHOR.TOP
    if not center:
        tf.margin_left=tf.margin_top=tf.margin_right=tf.margin_bottom=0
    tf.auto_size=MSO_AUTO_SIZE.NONE
    tf.word_wrap=False
    for i,line in enumerate(lines):
        p=tf.add_paragraph() if i else tf.paragraphs[0]
        p.alignment={'r':PP_ALIGN.RIGHT,'c':PP_ALIGN.CENTER,'l':PP_ALIGN.LEFT}[align]
        p.space_before=p.space_after=Pt(0)
        p.line_spacing=Pt(lh)
        r=p.add_run();r.text=line
        add_font(r,size,b,col)
        props=p._p.get_or_add_pPr()
        pr=OxmlElement('a:defRPr');pr.set('sz',str(round(size*100)));pr.set("b",str(int(b)))
        lat=OxmlElement('a:latin');lat.set('typeface',HEAD);pr.append(lat);props.append(pr)

def geometry(t,w,s,b,limit=None,shrink=.0,nowrap=False,lh=None):
    t=clean(t);start=s
    while True:
        step=lh or s*1.23
        lines=t.split('\n') if nowrap else wrap(t,w,s,b)
        used=(len(lines)-1)*step+s*1.19
        mx=max(reserve(line,s,b) for line in lines)
        if (not limit or used<=limit+.35) and mx<=w+.1:return lines,s,step,used
        if s-start<=-shrink+.01:raise ValueError(('текст не поместился',round(used),limit,round(mx),w,lines))
        s=round(s-.125,3)

class Deck:
    def __init__(self,base=BASE):
        self.out=base
        self.ppt=Presentation()
        self.ppt.slide_width=Pt(W)
        self.ppt.slide_height=Pt(H)
        prop=self.ppt.core_properties
        prop.title=TITLE
        prop.subject="Вариант 20. Защита практической работы по проектированию ИУС"
        prop.author="Дьяченко С. С."
        prop.last_modified_by=prop.author
        prop.comments=""
        prop.keywords="рекомендательная система, ИУС, МСМТ-253, вариант 20"
        self.pdf=fitz.open()
        self.pdf.set_metadata(dict(title=TITLE,author=prop.author,subject=prop.subject))
        self.i=0;self.spans=[];self.titles=[];self.notes=[];self.images={}
        self.notes_in=load(CODE/'notes.json')
    def add(self,title,section=None,source=None):
        self.i+=1
        self.slide=self.ppt.slides.add_slide(self.ppt.slide_layouts[6])
        self.page=self.pdf.new_page(width=W,height=H)
        self.titles.append(title)
        self.slide._element.cSld.set('name',title)
        self.slide.background.fill.solid()
        self.slide.background.fill.fore_color.rgb=rgb(PAPER)
        if section:
            self.pic('logo.png',40.5,21.75,30,30,desc="НИУ ВШЭ")
            self.t('Рекомендательная система видеоигр. '+section,81,25.5,720,9,False,INK,limit=18,name='running-title')
            self.t(str(self.i),885,24,45,15,False,INK,limit=22.5,name='slide-number')
            self.t(title,X,78.75,AREA,21,True,INK,limit=32.25,name='title')
            if source:self.t(source,X,498.75,AREA,9,False,BODY,limit=18,name='source')
        entry=self.notes_in[self.i-1]
        self.notes.append(dict(i=self.i,title=title,**entry))
        frame=self.slide.notes_slide.notes_text_frame
        frame.text=(f"Около {entry['sec']} с" if entry['sec'] else "Материал для ответов на вопросы")+"\n\n"+entry['body']+"\n\n"+entry['where']
        for p in frame.paragraphs:
            for r in p.runs:add_font(r,13,False,BODY)
    def pdf_text(self,items,x,y,w,s,b,color,align,step):
        for j,line in enumerate(items):
            wid=width(line,s,b)
            off=(w-wid)*{'l':0,'c':.5,'r':1}[align]
            yy=y+j*step
            paint(self.page,line,x,yy,s,b,color,w,align)
            self.spans.append((self.i,x+off,yy+.16*s,x+off+wid,yy+s*1.12,line,s))
    def t(self,txt,x,y,w,s=17.25,b=False,col=BODY,align="l",limit=None,shrink=.5,nowrap=False,lh=None,name=None):
        try:lines,s,step,h=geometry(txt,w,s,b,limit,shrink,nowrap,lh)
        except ValueError as e:raise ValueError((self.i,e)) from e
        self.pdf_text(lines,x,y,w,s,b,col,align,step)
        h=limit or h+s*.13
        assert 0<=x and x+w<=W+.12 and y>=0 and y+h<=H+.2,(txt,y+h)
        sh=self.slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,Pt(x),Pt(y),Pt(w),Pt(h))
        sh.fill.background();sh.line.fill.background();sh.shadow.inherit=False
        tag(sh,name or lines[0][:45])
        fill_frame(sh.text_frame,lines,s,b,col,step,align)
    def pic(self,f,x,y,w,h,crop=None,desc="Макет игрового сервиса"):
        path=CODE/'template'/f if f in ['logo.png','cover.png'] else ART/f
        buf=path.read_bytes()
        iw,ih=Image.open(BytesIO(buf)).size
        u,v,r,b=crop or (0,0,iw,ih)
        scale=min(w/(r-u),h/(b-v))
        ww,hh=(r-u)*scale,(b-v)*scale
        x+=(w-ww)/2;y+=(h-hh)/2
        sh=self.slide.shapes.add_picture(BytesIO(buf),Pt(x),Pt(y),Pt(ww),Pt(hh))
        tag(sh,desc,desc)
        if crop:
            sh.crop_left=u/iw;sh.crop_top=v/ih;sh.crop_right=1-r/iw;sh.crop_bottom=1-b/ih
            # В PDF берём исходный фрагмент снимка без изменения содержимого.
            image_page=fitz.open()
            p=image_page.new_page(width=iw,height=ih)
            p.insert_image(p.rect,stream=buf)
            self.page.show_pdf_page(fitz.Rect(x,y,x+ww,y+hh),image_page,0,clip=fitz.Rect(u,v,r,b))
            image_page.close()
        else:self.page.insert_image(fitz.Rect(x,y,x+ww,y+hh),stream=buf)
        return x,y,ww,hh
    def rule(self,x,y,x2,y2,c=INK,w=.9,arrow=False):
        self.page.draw_line((x,y),(x2,y2),color=fc(c),width=w)
        sh=self.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Pt(x),Pt(y),Pt(x2),Pt(y2))
        sh.line.color.rgb=rgb(c);sh.line.width=Pt(w);sh.shadow.inherit=False
        if arrow:
            l=hypot(x2-x,y2-y)
            a=(x2-x)/l;b=(y2-y)/l
            for i in [-1,1]:self.rule(x2,y2,x2-6*a+3*b*i,y2-6*b-3*a*i,c,w)
    def rect(self,x,y,w,h,color,outline=None):
        self.page.draw_rect(fitz.Rect(x,y,x+w,y+h),color=fc(outline) if outline else None,fill=fc(color),width=.9)
        sh=self.slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,Pt(x),Pt(y),Pt(w),Pt(h))
        sh.fill.solid();sh.fill.fore_color.rgb=rgb(color)
        if outline:sh.line.color.rgb=rgb(outline);sh.line.width=Pt(.9)
        else:sh.line.fill.background()
        sh.shadow.inherit=False

    def table(self,rows,widths,y,heights,size=15.75,align=None,x=X,w=AREA):
        # Вся таблица — единый объект Office. Строки можно добавлять и менять в PowerPoint.
        ws=[v*w/sum(widths) for v in widths]
        hs=heights if isinstance(heights,list) else [heights]*len(rows)
        assert len(hs)==len(rows) and y+sum(hs)<495,(self.i,y+sum(hs))
        table=self.slide.shapes.add_table(len(rows),len(ws),Pt(x),Pt(y),Pt(w),Pt(sum(hs))).table
        table.first_row=True;table.horz_banding=False;table.vert_banding=False
        for j,v in enumerate(ws):table.columns[j].width=Pt(v)
        for i,row in enumerate(rows):
            table.rows[i].height=Pt(hs[i])
            xx=x
            bk=INK if i==0 else TINT if i%2 else PAPER
            clr=PAPER if i==0 else BODY
            for j,(text,cw) in enumerate(zip(row,ws,strict=True)):
                cell=table.cell(i,j)
                cell.margin_left=cell.margin_right=Pt(7.2)
                cell.margin_top=cell.margin_bottom=Pt(2.1)
                cell.fill.solid();cell.fill.fore_color.rgb=rgb(bk)
                style=cell._tc.get_or_add_tcPr()
                for side in reversed(['L','R','T','B']):
                    ln=OxmlElement('a:ln'+side);ln.set("w","9525")
                    fill=OxmlElement("a:solidFill")
                    color=OxmlElement('a:srgbClr');color.set("val",RULE)
                    fill.append(color);ln.append(fill);style.insert(0,ln)
                al=align[j] if align else "l"
                self.page.draw_rect(fitz.Rect(xx,y,xx+cw,y+hs[i]),width=.62,color=fc(RULE),fill=fc(bk))
                try:lines,sz,step,used=geometry(str(text),cw-15,size,i==0,hs[i]-5,1.5,False,size*1.155)
                except ValueError as e:raise ValueError((self.i,i,j,e)) from e
                fill_frame(cell.text_frame,lines,sz,i==0,clr,step,al,True)
                self.pdf_text(lines,xx+7.2,y+(hs[i]-used)/2,cw-14.4,sz,i==0,clr,al,step)
                xx+=cw
            y+=hs[i]
        return y

    def save(self):
        self.pdf.set_toc([[1,t,n+1] for n,t in enumerate(self.titles)])
        self.pdf.save(self.out.with_suffix('.pdf'),garbage=4,deflate=True)
        self.pdf.close()
        self.ppt.save(self.out.with_suffix(".pptx"))
        complete_package(self)
        (TEMP/'notes.json').write_text(json.dumps(self.notes,ensure_ascii=False,indent=2))
        (TEMP/'spans.json').write_text(json.dumps(self.spans,ensure_ascii=False))
        collisions=[]
        for i,(p,x,y,xx,yy,t,s) in enumerate(self.spans):
            assert 0<=x<=xx<=W and 0<=y<=yy<=H,(p,t,xx,yy)
            for q,l,v,r,b,z,size in self.spans[i+1:]:
                if q!=p:break
                if min(xx,r)>max(l,x)+1 and min(yy,b)>max(y,v)+1:collisions.append([p,t,z])
        if collisions:raise AssertionError(collisions)
        print(f"Слайды {self.i}, текстовых строк {len(self.spans)}, доклад {sum(n['sec'] for n in self.notes)} с")
        print('Минимальный размер основного текста и ячеек',min(q[6] for q in self.spans if 116<q[2]<495))



def complete_package(deck):
    from zipfile import ZipFile
    from pptx.oxml.ns import qn
    # Библиотека хранит значения свойств образца и иногда не добавляет
    # явную ссылку на образец заметок для программ просмотра.
    def dump(node):return ET.tostring(node,encoding="UTF-8",xml_declaration=True,standalone=True)
    pptx=deck.out.with_suffix('.pptx')
    with fitz.open(deck.out.with_suffix('.pdf')) as pdf:
        cover=pdf[0].get_pixmap(matrix=fitz.Matrix(.4,.4)).tobytes('jpg',jpg_quality=93)
    with ZipFile(BytesIO(pptx.read_bytes())) as src,ZipFile(pptx,'w') as dest:
        rels=ET.fromstring(src.read('ppt/_rels/presentation.xml.rels'))
        rid=next(r.get('Id') for r in rels if r.get('Type').endswith('/notesMaster'))
        for entry in src.infolist():
            key=entry.filename
            raw=src.read(key)
            if key=='ppt/presentation.xml':
                node=ET.fromstring(raw)
                node.find(qn('p:sldSz')).set("type","screen16x9")
                if node.find(qn('p:notesMasterIdLst')) is None:
                    nl=ET.Element(qn('p:notesMasterIdLst'))
                    ET.SubElement(nl,qn('p:notesMasterId')).set(qn('r:id'),rid)
                    node.insert(1,nl)
                raw=dump(node)
            if key=='docProps/app.xml':
                node=ET.fromstring(raw)
                ns=node.nsmap[None]
                for name,val in [('Slides',deck.i),('Notes',deck.i),('PresentationFormat','Widescreen (16:9)'),
                                 ('Words',sum(len(t[5].split()) for t in deck.spans)),('Paragraphs',len(deck.spans))]:
                    node.find('{'+ns+'}'+name).text=str(val)
                node.find('{'+ns+'}HeadingPairs')[0][-1][0].text=str(deck.i)
                labels=node.find('{'+ns+'}TitlesOfParts')[0]
                labels.set("size",str(deck.i+1))
                for title in deck.titles:
                    ET.SubElement(labels,labels[0].tag).text=title
                raw=dump(node)
            if key=='docProps/thumbnail.jpeg':raw=cover
            dest.writestr(entry,raw)
