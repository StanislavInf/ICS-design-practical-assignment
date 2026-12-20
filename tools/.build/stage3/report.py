"""Сборка с тем же титульным листом и вёрсткой, что в первых двух частях."""
import sys
from io import BytesIO
from zipfile import ZipFile
from sections import *
from charts import figures,render
import book as template
import re

OUTBOOK=ST/BASE
ANNEX="Приложения к этапу 3. Расчётная книга, таблица денежных потоков, исходники диаграмм, контрольные примеры и протокол нагрузочного испытания размещены в папке Stage 3."
DGS=figures()
template.PAGES=PAGES
template.ST=ST
template.OUT=CHART
template.DGS=DGS
template.OUTBOOK=OUTBOOK
template.BOOK=BOOK=list(template.numbered_elements())
template.TOP1="Домашнее задание № 3"
template.TOP2="Этап 3. Технико-экономическое обоснование"
template.ADJUST={}

class PrintReport(template.Print):
    def note(self,t):
        super().note(ANNEX if t.startswith("Электронные приложения. В папке") else t)

class WordReport(template.Word):
    def note(self,t):
        super().note(ANNEX if t.startswith("Электронные приложения. В папке") else t)

def make_word(path):
    WordReport(path)
    # Ссылки и метаданные должны указывать только на эту часть отчёта.
    with ZipFile(BytesIO(path.read_bytes())) as before,ZipFile(path,"w") as after:
        for part in before.infolist():
            data=before.read(part.filename)
            if part.filename=="word/document.xml":
                data=data.replace(b"stage2_",b"stage3_")
            if part.filename=="docProps/core.xml":
                xml=data.decode().replace("архитектура решения","технико-экономическое обоснование")
                data=re.sub(r"(<dcterms:(created|modified) [^>]*>)[^<]+",r"\g<1>2026-12-20T10:20:48Z",xml).encode()
            after.writestr(part,data)

def build():
    render(DGS)
    tmp=ROOT/".local"/"stage3"/"book.pdf"
    tmp.parent.mkdir(exist_ok=True,parents=True)
    PrintReport(tmp,debug="--debug" in sys.argv)
    cover=tmp.with_name("covered.pdf")
    template.stamp_title(tmp,cover)
    # Times New Roman использует один глиф для обычного и мягкого дефиса.
    # В заголовке нужен обычный дефис и при копировании текста из PDF.
    with template.fitz.open(cover) as pdf:
        for ref,_,_,_,name,*_ in pdf[0].get_fonts():
            if name!="CustomBold":continue
            cmap=int(pdf.xref_get_key(ref,"ToUnicode")[1].split()[0])
            data=pdf.xref_stream(cmap)
            mapped=re.sub(rb"(?mi)^(<[0-9a-f]{4}>[ \t]+)<00ad>$",rb"\g<1><002d>",data)
            if mapped!=data:pdf.update_stream(cmap,mapped)
        pdf.save(OUTBOOK.with_suffix(".pdf"),garbage=4,deflate=True)
    make_word(OUTBOOK.with_suffix(".docx"))

if __name__=="__main__":build()
