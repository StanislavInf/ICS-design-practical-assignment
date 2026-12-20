"""Формирование печатного отчёта, редактируемого DOCX и приложений."""
from diagrams import *
from content import *
from reportlab.lib.utils import ImageReader
from reportlab.lib.pagesizes import A4
from html import escape
from functools import lru_cache
import os, tempfile, re
from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align, WD_TAB_ALIGNMENT as TA, WD_TAB_LEADER as TL
from docx.opc.constants import RELATIONSHIP_TYPE as RT

DGS=diagrams()
NAME="ИУС_Дьяченко_Этап2"
OUTBOOK=ST/NAME
TITLE="Проектирование рекомендательной системы видеоигр для игрового сервиса"
AUTHOR="Дьяченко Станислав Сергеевич"
TOP1="Домашнее задание № 2"
TOP2="Этап 2. Архитектура решения"
BODY="#121C24"
DARK="#102739"
LIGHT="#526577"
GRID="#9FB2C2"
W,H=A4
L=56.7
R=42.5
T=42.5
TW=W-L-R
for alias,font in [("T","Times New Roman"),("B","Times New Roman Bold"),("I","Times New Roman Italic")]:
    pdfmetrics.registerFont(TTFont(alias,str(FONTS/(font+".ttf"))))
@lru_cache(maxsize=50000)
def tw(s,sz,f):
    return pdfmetrics.stringWidth(s,f,sz)

def lines(text,sz,w,font="T",indent=0):
    parts=[]
    for j,s in enumerate(text.split("\n")):
        words=s.split()
        seq=[]
        while words:
            v=words.pop(0)
            if words and v.lower() in {"в","из","а","к","для","на","с","и","за","у","от","до","по","о","не","при","со","без","—","≥","×","№"}:
                v+="\xa0"+words.pop(0)
            seq.append(v)
        ln=""
        for word in seq:
            test=ln+" "+word if ln else word
            if tw(test,sz,font)<=w-(indent if not parts else 0):
                ln=test
                continue
            if ln:
                parts.append(ln)
            if tw(word,sz,font)>w:
                token=""
                for ch in word:
                    if tw(token+ch,sz,font)>w:
                        parts.append(token)
                        token=""
                    token+=ch
                word=token
            ln=word
        parts.append(ln)
    return parts

def caption(kind,n,text):
    return f"{kind} {n} – {text}"

def numbered_elements():
    nt=nf=0
    for i,(t,blocks) in enumerate(PAGES,3):
        result=[]
        for k,args in blocks:
            if k in ("screen","side","pic"):
                nf+=1
                args=(args[0],caption("Рисунок",nf,args[1]),*args[2:])
            if k=="table":
                nt+=1
                args=(caption("Таблица",nt,args[0]),*args[1:])
            result.append((k,args))
        yield (i,t,result)
BOOK=list(numbered_elements())
def sublevel(t):
    return bool(re.match(r"\d+\.\d+\.",t))
def toc():
    for no,title,blocks in BOOK:
        yield no,title,sublevel(title)
        if blocks and blocks[0][0]=="sub" and sublevel(blocks[0][1][0]):
            yield no,blocks[0][1][0],True

@lru_cache(None)
def im(name):
    path=ST/"Макеты"/(name+".png")
    a=ImageReader(str(path))
    w,h=a.getSize()
    return path,w/2,h/2
def dimensions(name,crop,width):
    path,w,h=im(name)
    x0,y0,x1,y1=crop or (0,0,w,h)
    assert 0<=x0<x1<=w and 0<=y0<y1<=h
    scale=width/(x1-x0)
    return path,scale*(y1-y0),scale,w,h,x0,y0,x1,y1


def drawscreen(c,name,x,y,width,crop=None,border=True):
    path,height,sc,iw,ih,x0,y0,x1,y1=dimensions(name,crop,width)
    c.saveState()
    clip=c.beginPath()
    clip.rect(x,y-height,width,height)
    c.clipPath(clip,stroke=0,fill=0)
    c.drawImage(str(path),x-x0*sc,y-(ih-y0)*sc,width=iw*sc,height=ih*sc)
    c.restoreState()
    if border:
        c.setStrokeColor(HexColor(GRID))
        c.setLineWidth(.4)
        c.rect(x,y-height,width,height)
    return height

def album():
    w,h=landscape(A4)
    c=Canvas(str(ST/"Макеты"/"Интерфейс_Этап2.pdf"),pagesize=(w,h),invariant=1)
    c.setAuthor(AUTHOR)
    c.setTitle("Интерфейс игрового сервиса «Маяк»")
    c.setDateFormatter(lambda *args:"D:20261220")
    for i,(file,label,desc) in enumerate(SCREENS,1):
        c.bookmarkPage(file)
        c.addOutlineEntry(label,file)
        c.setFont("SB",18)
        c.setFillColor(HexColor(INK))
        c.drawString(30,h-31,f"{i}. {label}")
        c.setFont("SB",11)
        c.setFillColor(HexColor(SEA))
        c.drawRightString(w-30,h-29,"ИГРОК" if i<4 else "АДМИНИСТРАТОР")
        c.setFont("Sans",11)
        c.setFillColor(HexColor(SLATE))
        assert wid(desc,11)<w-56,(label,desc)
        c.drawString(30,h-52,desc)
        _,iw,ih=im(file)
        width=min(w-62,(h-86)*iw/ih)
        drawscreen(c,file,(w-width)/2,h-67,width)
        c.showPage()
    c.save()

# Настройки страниц. Первый коэффициент меняет кегль, второй — интервалы.
ADJUST={}

class Print:
    def __init__(self,file,debug=False):
        self.c=c=Canvas(str(file),pagesize=A4,invariant=1)
        c.setTitle(TITLE+". "+TOP2)
        c.setAuthor(AUTHOR)
        c.setSubject("ИУС. Вариант 20")
        c.setCreator("ИУС · учебный проект")
        c.showPage()
        self.debug=debug
        self.missing=set()
        self.begin(2,"Оглавление")
        for n,label,subt in toc():
            indent=18 if subt else 0
            f="T" if subt else "B"
            size=13 if subt else 13.4
            self.y+=1.2 if subt else 3
            a=self.y
            self.write(label,L+indent,a,size,f,DARK)
            x0=L+indent+tw(label,size,f)+4
            c.setDash(1,2.7)
            c.setStrokeColor(HexColor("#7A8E9F"))
            c.setLineWidth(.45)
            c.line(x0,H-a-size+1,W-R-22,H-a-size+1)
            c.setDash()
            self.write(str(n),W-R,a,size,f,DARK,"right")
            c.linkRect("",f"pg{n}",(L,H-a-18,W-R,H-a+3),relative=0,thickness=0)
            self.y+=20
        self.y+=19
        self.note("Электронные приложения. В папке Stage 2 размещены схемы, макеты экранов, описание прототипа, исходный код, манифест MCP и материалы проверок.")
        self.finish()
        for n,title,blocks in BOOK:
            self.begin(n,title)
            for kind,args in blocks:
                old=self.y
                getattr(self,kind)(*args)
                if self.debug:print("  ",kind,round(self.y-old),str(args[0])[:24])
            self.finish()
        c.save()
        if self.missing:print("missing glyphs",self.missing)

    def begin(self,n,title):
        self.n=n
        self.y=T
        self.f,self.sp=ADJUST.get(n,(1,1))
        self.c.bookmarkPage(f"pg{n}")
        self.c.addOutlineEntry(title,f"pg{n}",level=int(sublevel(title)))
        self.para(title,16.3,"B",0,10,False,DARK)

    def finish(self):
        self.write(str(self.n),W/2,H-31,11,"T",BODY,"center")
        self.c.showPage()
        print(f"{self.n:2}   {self.y-T:5.1f}  reserve {H-T-self.y:6.1f}", "OVER" if self.y>H-T else "")

    def write(self,s,x,y,size,font="T",color=BODY,align="left",fill=0):
        m=pdfmetrics.getFont(font).face.charToGlyph
        self.missing.update(ch for ch in s if ord(ch) not in m)
        c=self.c
        c.setFont(font,size)
        c.setFillColor(HexColor(color))
        baseline=H-y-size*.91
        if align=="center":c.drawCentredString(x,baseline,s)
        elif align=="right":c.drawRightString(x,baseline,s)
        elif fill and " " in s:
            gap=(fill-tw(s,size,font))/s.count(" ")
            txt=c.beginText(x,baseline)
            txt.setFont(font,size)
            if gap<size*.47:txt.setWordSpace(gap)
            txt.textOut(s)
            txt.setWordSpace(0)
            c.drawText(txt)
        else:c.drawString(x,baseline,s)

    def para(self,s,size,font="T",indent=0,after=7,justify=True,color=BODY,x=L,w=TW,center=False):
        size*=self.f
        ll=lines(s,size,w-1,font,indent)
        for j,line in enumerate(ll):
            dx=0 if j else indent
            self.write(line,x+w/2 if center else x+dx,self.y,size,font,color,
                       "center" if center else "left",w-dx if j<len(ll)-1 and justify else 0)
            self.y+=size*1.194
        self.y+=after*self.sp

    def p(self,s,sz=13.5):
        self.para(s,sz,indent=29)
    def sub(self,s):
        self.y+=3*self.sp
        self.para(s,13.8,"B",after=5,justify=False,color=DARK)
    def note(self,s):
        self.y+=2*self.sp
        start=self.y
        self.para(s,11.85,indent=0,after=0,color="#344C60",x=L+11,w=TW-16,justify=False)
        self.c.setStrokeColor(HexColor("#648FA1"))
        self.c.setLineWidth(1.45)
        self.c.line(L+1,H-start,L+1,H-self.y)
        self.y+=8*self.sp
    def ref(self,label,url):
        self.para(label,12.5,after=1 if url else 5.5,justify=False)
        if url:
            start=self.y
            self.para(url,10.9,after=5,justify=False,x=L+17,w=TW-17,color="#185D7A")
            self.c.linkURL(url,(L+17,H-self.y+4,L+17+tw(url,10.9*self.f,"T"),H-start+1))
    def pic(self,n,cap):
        d=DGS[n-1]
        self.y+=3*self.sp
        self.y+=d.h*TW/1000
        d.paint(self.c,L,H-self.y,TW)
        self.figtext(cap)
    def figtext(self,cap):
        self.y+=5*self.sp
        self.para(cap,11.8,"I",after=10,justify=False,color=DARK,center=True)
    def screen(self,name,cap,crop,width):
        self.y+=2*self.sp
        actual=width*TW
        self.y+=drawscreen(self.c,name,L+(TW-actual)/2,H-self.y,actual,crop)
        self.figtext(cap)
    def side(self,name,cap,crop,title,ps,w):
        self.y+=4*self.sp
        x=L+w*TW+17
        width=TW-w*TW-17
        y2=self.y+drawscreen(self.c,name,L,H-self.y,w*TW,crop)
        self.para(title,13.6,"B",after=8,justify=False,x=x,w=width)
        for p in ps:
            self.para(p,12.5,after=6,justify=False,x=x,w=width)
        self.y=max(y2,self.y)
        self.figtext(cap)
    def table(self,cap,ws,rows,sz,pad,center):
        self.y+=2*self.sp
        self.para(cap,12.1,"B",after=5,justify=False,color=DARK)
        widths=[v*TW/100 for v in ws]
        c=self.c
        sz*=self.f
        dy=sz*1.17
        px=5.4
        for j,row in enumerate(rows):
            split=[lines(s,sz,w-2*px-1,"B" if not j else "T") for s,w in zip(row,widths)]
            hh=max(map(len,split))*dy+pad*2*self.sp
            x=L
            for i,(w,slices) in enumerate(zip(widths,split)):
                c.setFillColor(HexColor("#E4EDF3" if not j else "#F6F9FB" if not j%2 else WHITE))
                c.setLineWidth(.48)
                c.setStrokeColor(HexColor(GRID))
                c.rect(x,H-self.y-hh,w,hh,stroke=1,fill=1)
                yy=self.y+(hh-len(slices)*dy)/2
                for v in slices:
                    align=i in center
                    self.write(v,x+w/2 if align else x+px,yy,sz,"B" if not j else "T",
                               DARK if not j else BODY,"center" if align else "left")
                    yy+=dy
                x+=w
            self.y+=hh
        self.y+=9*self.sp


def stamp_title(file,out):
    title=fitz.open(ROOT/"Stage 1"/"ИУС_Дьяченко_Этап1.pdf")
    top=title[0]
    top.add_redact_annot(fitz.Rect(194,258,485,313),fill=(1,1,1))
    top.apply_redactions()
    path=str(FONTS/"Times New Roman Bold.ttf")
    font=fitz.Font(fontfile=path)
    for text,sz,y in [(TOP1,16,283.45),(TOP2,14,300)]:
        x=337-font.text_length(text,fontsize=sz)/2
        top.insert_text((x,y),text,fontfile=path,fontname="CustomBold",fontsize=sz)
    master=fitz.open(file)
    master[0].show_pdf_page(master[0].rect,title,0)
    meta=master.metadata
    meta.update(creationDate="D:20261220",modDate="D:20261220",producer="ИУС · Вариант 20")
    master.set_metadata(meta)
    master.subset_fonts()
    master.save(out,garbage=4,deflate=True)
    master.close()
    title.close()


def print_pdf():
    (ROOT/".local").mkdir(exist_ok=True)
    temp=ROOT/".local"/"raw-stage2.pdf"
    Print(temp,debug="--debug" in sys.argv)
    stamp_title(temp,OUTBOOK.with_suffix(".pdf"))


def el(tag,**kw):
    a=OxmlElement("w:"+tag)
    for key,val in kw.items():
        a.set(qn("w:"+key),str(val))
    return a


def styled(par,text,size,b=False,i=False,color=BODY):
    r=par.add_run(text)
    r.font.name="Times New Roman"
    r.font.size=Pt(round(size*2)/2)
    r.bold=b
    r.italic=i
    r.font.color.rgb=RGBColor.from_string(color.lstrip("#"))
    return r


def para_fmt(a,leading,before=0,after=0,indent=0,align=Align.LEFT,keep=False,new=False):
    f=a.paragraph_format
    f.space_before=Pt(before)
    f.space_after=Pt(after)
    f.left_indent=Pt(0)
    f.right_indent=Pt(0)
    f.first_line_indent=Pt(indent)
    f.alignment=align
    f.line_spacing=Pt(leading)
    f.keep_with_next=keep
    f.keep_together=False
    f.widow_control=False
    f.page_break_before=new
    a._p.get_or_add_pPr().append(el("snapToGrid",val="0"))
    return a


def hyperlink(par,text,anchor=None,url=None,size=12,col=INK,b=False):
    obj=el("hyperlink")
    if url:
        obj.set(qn("r:id"),par.part.relate_to(url,RT.HYPERLINK,is_external=True))
    else:
        obj.set(qn("w:anchor"),anchor)
    r=styled(par,text,size,b=b,color=col)
    obj.append(r._r)
    par._p.append(obj)


def wordtable(doc,widths,grid=True,pad=5):
    t=doc.add_table(rows=0,cols=len(widths))
    t.autofit=False
    t.alignment=1
    rules=el("tblBorders")
    for edge in ("top","left","bottom","right","insideH","insideV"):
        rules.append(el(edge,val="single" if grid else "nil",sz=4,color=GRID[1:]))
    pr=t._tbl.tblPr
    pr.append(rules)
    mar=el("tblCellMar")
    for orient in ("left","right","top","bottom"):
        mar.append(el(orient,w=int(pad*20) if orient in ("left","right") else 0,type="dxa"))
    pr.append(mar)
    for col,v in zip(t.columns,widths):
        col.width=Pt(v*TW/100)
    return t


def wordimage(a,file,w,h,crop=None):
    para_fmt(a,h+3,0,0,0,Align.CENTER,True)
    r=styled(a,"",1)
    image=r.add_picture(str(file),width=Pt(w),height=Pt(h))
    image._inline.docPr.set("descr",file.stem)
    if crop:
        iw,ih,x0,y0,x1,y1=crop
        fill=image._inline.graphic.graphicData.pic.blipFill
        src=OxmlElement("a:srcRect")
        for key,val in zip("ltrb",(x0/iw,y0/ih,(iw-x1)/iw,(ih-y1)/ih)):
            src.set(key,str(round(100000*val)))
        fill.insert(1,src)


def wordshot(a,name,crop,w):
    file,h,_,iw,ih,x0,y0,x1,y1=dimensions(name,crop,w)
    wordimage(a,file,w,h,(iw,ih,x0,y0,x1,y1) if crop else None)


class Word:
    def __init__(self,path):
        self.doc=d=Document(ROOT/"Stage 1"/"ИУС_Дьяченко_Этап1.docx")
        root=d._element.body
        for e in list(root)[28:]:
            if not e.tag.endswith("}sectPr"):
                root.remove(e)
        for r in list(d.part.rels.values()):
            if r.reltype==RT.IMAGE and r.rId!="rId8":
                d.part.drop_rel(r.rId)
        for item in root.xpath(".//w:lastRenderedPageBreak"):
            item.getparent().remove(item)
        d.paragraphs[7].runs[0].text=TOP1
        d.paragraphs[8].runs[0].text=TOP2
        d.core_properties.title=TITLE+". "+TOP2
        d.core_properties.subject="Проектирование информационно-управляющих систем"
        d.core_properties.author=AUTHOR
        d.core_properties.last_modified_by="Дьяченко С. С."
        d.core_properties.keywords="ИУС, вариант 20, архитектура решения"
        d.core_properties.comments=""
        for name in ("Heading 1","Heading 2"):
            st=d.styles[name]
            st.font.name="Times New Roman"
            fonts=st.element.get_or_add_rPr().rFonts
            for key in list(fonts.attrib):
                if "theme" in key.lower():
                    del fonts.attrib[key]
        self.heading(2,"Оглавление")
        for no,t,minor in toc():
            a=para_fmt(d.add_paragraph(),20,0 if minor else 2.5,0,0)
            a.paragraph_format.left_indent=Pt(18 if minor else 0)
            a.paragraph_format.tab_stops.add_tab_stop(Pt(TW-1),TA.RIGHT,TL.DOTS)
            hyperlink(a,t,anchor=f"stage2_{no}",size=13 if minor else 13.5,b=not minor,col=DARK)
            styled(a,"\t",12)
            a.add_run()._r.append(el("fldChar",fldCharType="begin"))
            code=el("instrText")
            code.set(qn("xml:space"),"preserve")
            code.text=f" PAGEREF stage2_{no} \\h "
            a.add_run()._r.append(code)
            a.add_run()._r.append(el("fldChar",fldCharType="separate"))
            styled(a,str(no),13,b=not minor)
            a.add_run()._r.append(el("fldChar",fldCharType="end"))
        self.note("Электронные приложения. В папке Stage 2 размещены схемы, макеты экранов, описание прототипа, исходный код, манифест MCP и материалы проверок.")
        for no,title,blocks in BOOK:
            self.heading(no,title)
            for kind,args in blocks:
                getattr(self,kind)(*args)
        d.save(path)
        # Удалить счётчики первого отчёта, перенесённые вместе с титулом.
        from zipfile import ZipFile
        from io import BytesIO
        source=BytesIO(path.read_bytes())
        with ZipFile(source) as z, ZipFile(path,"w") as out:
            for part in z.infolist():
                data=z.read(part.filename)
                if part.filename=="docProps/app.xml":
                    text=data.decode()
                    body=" ".join(d._element.body.xpath(".//w:t/text()"))
                    stats=dict(Pages=len(BOOK)+2, Words=len(body.split()), Characters=len(re.sub(r"\s+","",body)),
                               CharactersWithSpaces=len(body),Paragraphs=len(d._element.body.xpath(".//w:p")))
                    for field,v in stats.items():
                        text=re.sub(f"<{field}>.*?</{field}>",f"<{field}>{v}</{field}>",text)
                    data=re.sub(r"<(TotalTime|Lines)>[0-9]+</\1>","",text).encode()
                out.writestr(part,data)

    def heading(self,no,t):
        a=para_fmt(self.doc.add_paragraph(style="Heading 2" if sublevel(t) else "Heading 1"),
                   20,0,8,keep=True,new=True)
        a._p.append(el("bookmarkStart",id=no,name=f"stage2_{no}"))
        styled(a,t,16,True,color=DARK)
        a._p.append(el("bookmarkEnd",id=no))

    def p(self,s,sz):
        a=para_fmt(self.doc.add_paragraph(),sz*1.164,0,6,29,Align.JUSTIFY)
        styled(a,s,sz)

    def sub(self,s):
        numbered=sublevel(s)
        a=para_fmt(self.doc.add_paragraph(style="Heading 2" if numbered else "Normal"),16.2,3,4,keep=True)
        styled(a,s,13.5,True,color=DARK)

    def note(self,s):
        a=para_fmt(self.doc.add_paragraph(),13.95,4,6)
        a.paragraph_format.left_indent=Pt(11)
        b=el("pBdr")
        b.append(el("left",val="single",sz=10,color="648FA1",space=7))
        a._p.get_or_add_pPr().append(b)
        styled(a,s,11.5,color="#344C60")

    def ref(self,label,url):
        a=para_fmt(self.doc.add_paragraph(),14.65,0,1 if url else 5.5)
        styled(a,label,12.5)
        if url:
            a=para_fmt(self.doc.add_paragraph(),12.6,0,5,17)
            hyperlink(a,url,url=url,size=10.5,col="#185D7A")

    def figtext(self,t):
        a=para_fmt(self.doc.add_paragraph(),14.3,3,8,0,Align.CENTER)
        styled(a,t,11.5,i=True,color=DARK)
    def screen(self,name,cap,crop,width):
        wordshot(self.doc.add_paragraph(),name,crop,width*(TW-1))
        self.figtext(cap)
    def pic(self,n,cap):
        d=DGS[n-1]
        path=OUT/"Рисунки"/(d.slug+".png")
        wordimage(self.doc.add_paragraph(),path,TW-1,d.h*(TW-1)/1000)
        self.figtext(cap)

    def side(self,name,cap,crop,title,ps,w):
        t=wordtable(self.doc,[w*100,100-w*100],False,0)
        row=t.add_row()
        row._tr.get_or_add_trPr().append(el("cantSplit"))
        left,right=row.cells
        left.width=Pt(TW*w)
        right.width=Pt(TW*(1-w))
        wordshot(left.paragraphs[0],name,crop,TW*w-2)
        a=para_fmt(right.paragraphs[0],16.1,0,6,keep=True)
        a.paragraph_format.left_indent=Pt(16)
        styled(a,title,13,True)
        for s in ps:
            a=para_fmt(right.add_paragraph(),14.5,0,6)
            a.paragraph_format.left_indent=Pt(16)
            styled(a,s,12.5)
        self.figtext(cap)

    def table(self,cap,ws,rows,sz,pad,center):
        a=para_fmt(self.doc.add_paragraph(),14.2,2,4,keep=True)
        styled(a,cap,12,True,color=DARK)
        t=wordtable(self.doc,ws)
        for j,content in enumerate(rows):
            row=t.add_row()
            pr=row._tr.get_or_add_trPr()
            pr.append(el("cantSplit"))
            if not j: pr.append(el("tblHeader"))
            for i,(cell,s) in enumerate(zip(row.cells,content)):
                cell.width=Pt(TW*ws[i]/100)
                cell.vertical_alignment=1
                cell._tc.get_or_add_tcPr().append(el("shd",fill="E4EDF3" if not j else "F6F9FB" if not j%2 else "FFFFFF"))
                a=para_fmt(cell.paragraphs[0],sz*1.15,pad-.35,pad-.35,0,Align.CENTER if i in center else Align.LEFT)
                styled(a,s,sz-.13,b=j==0,color=DARK if not j else BODY)
        a=para_fmt(self.doc.add_paragraph(),5.5,0,0)
        styled(a,"",2)


def write_review():
    # Матрица и неизменяемые приложения основаны на исходной нумерации и таблицах отчёта.
    base=ST/"Проверка"
    base.mkdir(exist_ok=True)
    with (base/"traceability.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.writer(f,delimiter=";",lineterminator="\n")
        writer.writerow(TRACE[0]+["Реализация в архитектуре","Прототип","Проверки"])
        import ast
        tests=[x.name for x in ast.walk(ast.parse((ST/"Прототип"/"test_stage2.py").read_text(encoding="utf-8")))
               if isinstance(x,ast.FunctionDef) and x.name.startswith("test_")]
        for row,op in zip(TRACE[1:],OPERATIONS):
            cases=[x for x in tests if x.startswith("test_"+row[5]+"_")]
            assert cases,row[5]
            writer.writerow(row+list(op)+[", ".join(cases)])

    def md(rows):
        return "\n".join("| "+" | ".join(row)+" |" for row in (rows[:1]+[["---"]*len(rows[0])]+rows[1:]))
    threats="""# Модель угроз для проверки каталога

Версия 1.0 от 20.12.2026. Схемы 5, 7 и 8 см. в [альбоме](Диаграммы/Архитектура_Этап2.pdf).
Меры прототипа проверяются в [тестах](Прототип/test_stage2.py).

## Активы и границы доверия

Защищаются каталог, отзывы и оценки, связь товара с игрой и платформой, снимок предложения,
ключ администратора и журнал действий. Внешняя строка, ответ модели, аргументы инструмента
и решение браузера проходят отдельные проверки. В модели предполагается доверие к коду
управляющей программы, проверенному манифесту и локальному владельцу стенда.

| Переход | Что разрешено | Что проверяется |
| --- | --- | --- |
| Выгрузка → source.read → harness | Передать описание одной назначенной строки | Схема, размер, совпадение с источником, признаки посторонних инструкций |
| Harness → агент | Передать признаки товара, учебные примеры и результат сверки | Отсутствие отзывов, токенов, имён авторов и доступа к БД |
| Агент → harness → сервер инструмента | Вернуть JSON с предложенным действием | Белый список, этап, id, лимиты, допустимые поля и результат |
| Черновик → каталог | Изменить одну запись через ядро | Права оператора, актуальность версии, данные источника, допустимость, атомарность |
| Клиент → отчёты | Передать интервал и выбрать сводку | Права на сервере, хронология дат, отсутствие личных данных в результате |

## Сценарии и меры

"""+md(THREATS)+"""

## Приоритеты

1. T01–T05 и T07 проверяются до публикации, так как ошибка может раскрыть данные или изменить каталог. Нарушение контроля прав или версий блокирует выпуск.
2. Для T06 допустима передача строки на ручную проверку. Сбой импорта не должен прерывать выдачу игрокам.
3. До развёртывания требуются проверка изоляции ОС, отдельные полномочия для БД, защищённая копия журнала и контроль исчерпания ресурсов. Учебный ключ администратора действует только до остановки локального сервера.

## Проверка принципа zero trust

Успешный поиск игры сам по себе не удостоверяет тип товара. На VG-108 в тесте
overconfident_agent политика намеренно запрашивает приём аксессуара. Отдельная проверка
оборудования возвращает строку человеку. При подмене id запрет действует и в клиенте,
и в сервере MCP. Отсутствие запрещённых слов в строке не служит разрешением на публикацию.

Если в будущем подключить LLM к аудиту релевантности, её вход ограничивается обезличенными
полями режима, агрегатов и пояснения. Личный профиль, тексты отзывов и доступ к записи исключены.
Предложение проверяется по журналу ранжирования. На стенде внешняя модель не подключена.

Использованы [NIST SP 800-207](https://csrc.nist.gov/pubs/sp/800/207/final),
[OWASP LLM01](https://genai.owasp.org/llmrisk/llm01-prompt-injection/),
[OWASP LLM06](https://genai.owasp.org/llmrisk/llm062025-excessive-agency/)
и [описание ограничений Python audit hooks](https://docs.python.org/3/library/sys.html#sys.addaudithook).
"""
    (ST/"Модель_угроз.md").write_text(threats,encoding="utf-8")
    review="""# Журнал реализации второго этапа

20.12.2026 · Вариант 20 · Проект к демонстрации и защите

Основание — [задание, с. 2–3](../Задание/Описание%20задания.pdf),
[вариант 20](../Задание/Вариант%2020.pdf) и [спецификация 1.0](../Stage%201/SDD/spec.md).
Версия основания в Git — bb0c116579df4e1692c90431c0f85099784ca636.
Содержимое spec.md соответствует объекту 96e3505c0b9e6af7699d770c17ba5f6dba6d868f.

## Подготовка артефактов с участием ИИ

"""+md(JOURNAL)+"""

## Принятые при подготовке решения

| Основание | Что сделано с участием ИИ | Проверяемый результат | Контроль |
| --- | --- | --- | --- |
| E03–E07, повторный ввод | Добавлен путь через каталог после исключения игры из списка | В браузере балл PORT-PC изменён с 5 на 4 | Демо, ожидается |
| E09–E12, Q1–Q4 | Разделены расчёт векторов и проверка каталога. Зафиксирован знак разности метрик | Проверки нехватки данных, ошибки и превышения времени. Порог Q2 на реальном срезе не проверялся | Защита, ожидается |
| K1 и K3 | Исправлен первоначальный учёт смены платформы как нового сеанса | test_k1_k3_sessions_and_empty | Демо, ожидается |
| E01, P2 | Добавлены сверка исходной строки и запрет публикации при явных признаках оборудования | Тесты version_gate и overconfident_agent | Демо, ожидается |
| Сравнение вариантов | Подготовлены правила и байесовская политика. Зафиксированы отдельные ошибки на чехле и русской фразе | [Контрольный прогон](Проверка/AV-20.json) | Защита, ожидается |
| Вопрос о роли языковой модели | Описана отдельная проверка релевантности администратором. Внешние вызовы отключены | Раздел 6.4 и [модель угроз](Модель_угроз.md) | Защита, ожидается |
| Представление результатов | Собраны схемы, макеты, PDF, DOCX, матрица, журнал, ссылки и порядок запуска | [Матрица](Проверка/traceability.csv), [инструкция](README.md) | Защита, ожидается |

## Контрольные точки

| Предмет | Кто принимает решение | Статус |
| --- | --- | --- |
| G1. Спецификация первого этапа | Преподаватель | В [gates.json](../Stage%201/SDD/review/gates.json) статус pending |
| G2. План в цикле SDD | Проверяющий плана | В gates.json статус pending. Задачи предварительные |
| Публикация очередной позиции | Администратор игрового сервиса | На каждый идентификатор и версию требуется отдельное решение. В исходном наборе решений нет |
| Демонстрация прототипа и защита архитектуры | Преподаватель | Ожидаются. Согласование не зарегистрировано |

Журнал вызовов прототипа хранится отдельно от этого журнала проекта. [Пример событий](Проверка/tool-calls.csv)
содержит только действия агента и harness. На экранах показано автоматическое воспроизведение
действий оператора в одноразовой БД. Оно не фиксирует решения рецензента.

При получении рецензии следует указать проверенную версию, дату и конкретное решение.
Обсуждение замечаний само по себе не меняет статус согласования.
"""
    (ST/"Журнал.md").write_text(review,encoding="utf-8")


if __name__=="__main__":
    print_pdf()
    Word(OUTBOOK.with_suffix(".docx"))
    album()
    write_review()


