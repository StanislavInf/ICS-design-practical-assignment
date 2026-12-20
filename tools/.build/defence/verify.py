"""Контроль слайдов, заметок, цифр, ссылок и переносимого комплекта."""
import os
import posixpath
import stat
import subprocess
import tempfile
from urllib.parse import unquote, urlsplit
from zipfile import ZIP_DEFLATED

import openpyxl
from canvas20 import (BASE, CODE, DEST, HEAD, ROOT, SPEECH, TEMP, ET, BytesIO, Path,
                      Presentation, ZipFile, clean, fitz, load, qn, re, sys, Pt)

sys.path.insert(0,str(CODE.parent/'stage3'))
from model import TWO

PPTX=BASE.with_suffix('.pptx')
PDF=BASE.with_suffix('.pdf')
OUT=BASE.with_suffix('.zip')

def norm(text):
    return re.sub(r'\s+','',clean(text))

def verify_office():
    slides=Presentation(PPTX)
    assert len(slides.slides)==22
    assert (slides.slide_width,slides.slide_height)==(Pt(960),Pt(540))
    notes=load(CODE/'notes.json')
    assert len(notes)==22 and sum(x['sec']>0 for x in notes)==15
    assert all(not n['sec'] for n in notes[15:])
    tables=[]
    charts=[]
    data=[]
    headings=[]
    for i,(s,note) in enumerate(zip(slides.slides,notes,strict=True),1):
        headings.append(s._element.cSld.get('name'))
        assert s.has_notes_slide
        txt=s.notes_slide.notes_text_frame.text
        assert note['where'] in txt and note['body'] in txt
        parts=[]
        for shape in s.shapes:
            assert min(shape.top,shape.left)>=0
            assert shape.top+shape.height<=slides.slide_height+1
            assert shape.left+shape.width<=slides.slide_width+1
            if shape.has_table:
                tables.append(i)
                parts.extend(cell.text for cell in shape.table.iter_cells())
            if shape.has_text_frame:parts.append(shape.text)
            if shape.has_chart:charts.append((i,shape.chart))
        if i>1:assert headings[-1] in parts and str(i) in parts
        names=s._element.xpath('.//a:r/a:rPr/a:latin/@typeface')
        assert names and set(names)=={HEAD}
        data.append('\n'.join(parts))
    assert tables==[5,9,10,11,13,16,17,18,21]
    assert [i for i,_ in charts]==[12]
    chart=charts[0][1]
    assert len(chart.series)==2
    timing=next(x.table for x in slides.slides[9].shapes if x.has_table)
    results=load(DEST/'Проверка'/'Сверка.json')
    for j,key in enumerate(('first','repeat'),1):
        for r,k in enumerate(('offered','success_1s','late_correct','expired'),1):
            assert int(norm(timing.cell(r,j).text))==results[key][k]
    assert all(n in norm(data[9]) for n in ['18000','2990','15007','17100','1324,1','1323,7'])
    assert all(n in norm(data[12]) for n in ['36,36%','414,7','–498,1'])
    with ZipFile(PPTX) as z:
        names=set(z.namelist())
        assert not z.testzip() and len(names)==len(z.namelist())
        assert len([p for p in names if re.fullmatch('ppt/notesSlides/notesSlide[0-9]+[.]xml',p)])==22
        for f in names:
            if f.endswith(('.xml','.rels')):
                elem=ET.fromstring(z.read(f))
                if not f.endswith('.rels'):continue
                base=posixpath.dirname(posixpath.dirname(f))
                for link in elem:
                    target=link.get('Target')
                    assert link.get('TargetMode')!='External',(f,target)
                    dest=posixpath.normpath(posixpath.join(base,unquote(target))).lstrip('/')
                    assert dest in names,(f,dest)
        app=ET.fromstring(z.read("docProps/app.xml"))
        assert app.findtext('{*}Slides')==app.findtext('{*}Notes')=='22'
        assert [v.text for v in app.find('{*}TitlesOfParts')[0]][1:]==headings
        prs=ET.fromstring(z.read('ppt/presentation.xml'))
        assert len(prs.find(qn('p:notesMasterIdLst')))==1
        imgs=[z.read(f) for f in names if f.startswith('ppt/media/')]
        for asset in ('cover.png','logo.png'):
            assert (CODE/'template'/asset).read_bytes() in imgs
        wb=openpyxl.load_workbook(BytesIO(z.read(next(f for f in names if f.endswith('.xlsx')))),data_only=True)
        rows=list(wb.active.values)
        assert len(rows)==77
        for i,key in enumerate(['cum','dcum']):
            series=chart.series[i]
            assert rows[i*39][1]==series.name
            assert len(series.values)==37
            for m,s in enumerate(TWO['flows']):
                month,value=rows[i*39+1+m]
                assert month==m and abs(value-s[key])<.000001
                assert abs(value-series.values[m])<.000001
        wb.close()
    print(f'PowerPoint — 22 слайда с заметками, {len(tables)} таблиц, диаграмма с 2 рядами по 37 месяцев. Связи Office проверены.')
    return headings,data,notes

def verify_pdf(headings,data,notes):
    with fitz.open(PDF) as d, fitz.open(SPEECH) as script:
        assert len(d)==22 and len(script)==8
        assert headings==[x[1] for x in d.get_toc()]
        assert len(script.get_toc())==30
        texts=[]
        for i,page in enumerate(d):
            assert (page.rect.width,page.rect.height)==(960,540)
            fonts=page.get_fonts()
            assert all(t[3].startswith(HEAD) and d.extract_font(t[0])[3] for t in fonts)
            block=page.get_text()
            texts.append(norm(block))
            assert '\ufffd' not in block and '\x00' not in block
            for line in data[i].splitlines():
                assert norm(line) in texts[-1],(i,line)
            for word in page.get_text('words'):
                assert page.rect.contains(fitz.Rect(*word[:4])),(i,word)
            assert norm(notes[i]['body']) in norm(script[i//3].get_text())
            assert norm(notes[i]['where']) in norm(script[i//3].get_text())
        assert '--temporary' in script[-1].get_text()
        for i in range(1,4):
            with fitz.open(ROOT/f'Stage {i}'/f'ИУС_Дьяченко_Этап{i}.pdf') as report:
                assert len(report)==[0,12,25,24][i]
    print('PDF — текст всех слайдов и 22 заметок совпал. Проверены закладки, формат и шрифты.')

def quicklook(data):
    from lxml import html
    preview=next((TEMP/'quick').glob('ИУС*.qlpreview/Preview.html'))
    assert preview.stat().st_mtime>=PPTX.stat().st_mtime,'Обновите предварительный просмотр текущего файла'
    pages=html.parse(str(preview)).xpath('//div[@class="slide"]')
    assert len(pages)==22
    for i,p in enumerate(pages):
        contents=norm(p.text_content())
        for row in data[i].splitlines():
            assert norm(row) in contents,(i+1,row)
        for src in p.xpath('.//img/@src'):
            assert (preview.parent/src).is_file()
    with fitz.open(preview.parent/pages[11].xpath('.//img/@src')[-1]) as chart:
        assert chart[0].rect.width==532
    print('macOS Quick Look — все 22 слайда распознаны и содержат полный текст.')

def files():
    out={'README.md':ROOT/'README.md'}
    # В комплект входят только файлы этапов, условия, защита и утилиты проверки.
    manifest=subprocess.check_output(['git','ls-files','-z','--','Stage 1','Stage 2','Stage 3','Задание'],cwd=ROOT)
    for name in manifest.decode().split('\0'):
        if name and not any(p.startswith('.') for p in Path(name).parts):
            assert not name.endswith(('.zip','.sqlite3'))
            out[name]=ROOT/name
    for name in ('tools/sdd.py','tools/.build/case.txt','tools/.build/model.json',
                 'tools/.build/tasks.template.md','tools/.build/plan.template.md',
                 'tools/.build/defence/recheck.py'):
        out[name]=ROOT/name
    for path in [PPTX,PDF,SPEECH,DEST/'README.md',DEST/'Проверка'/'README.md',
                 DEST/'Проверка'/'Сверка.json',*(DEST/'Проверка'/'Нагрузка'/n for n in ('minutes.csv','N01.json','requests.csv.gz'))]:
        out[path.relative_to(ROOT).as_posix()]=path
    for n,path in out.items():
        assert path.is_file() and path.stat().st_size and not path.is_symlink(),n
        if not n.endswith('.md'):continue
        for u in re.findall(r'\]\(([^)]+)\)',path.read_text()):
            url=urlsplit(u)
            if url.scheme or not url.path:continue
            target=posixpath.normpath(posixpath.join(posixpath.dirname(n),unquote(url.path)))
            assert target in out or any(f.startswith(target+'/') for f in out),(n,u)
    print('Локальные ссылки проверены в комплекте из',len(out),'файлов.')
    return out

def portable(all_files):
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        trail=Path(tmp)/OUT.name
        with ZipFile(trail,'w',compression=ZIP_DEFLATED,compresslevel=7) as z:
            for k,source in sorted(all_files.items()):z.write(source,k)
        with ZipFile(trail) as z:
            assert not z.testzip() and len(z.namelist())==len(all_files)
            assert z.getinfo("Stage 2/Демо.command").external_attr>>16 & stat.S_IXUSR
            assert all(n.split('/')[0] in ['README.md','Stage 1','Stage 2','Stage 3','Задание','Защита','tools'] for n in z.namelist())
            z.extractall(tmp)
        for argv in [['tools/sdd.py','check'],['-m','unittest','discover','-s','Stage 2/Прототип'],
                     ['tools/.build/defence/recheck.py','--save']]:
            proc=subprocess.run([sys.executable,'-B',*argv],cwd=tmp,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=150)
            assert proc.returncode==0,(argv,proc.stdout[-800:])
            print(proc.stdout.strip().split('\n')[-1])
            if '-m' in argv:assert 'Ran 32 tests' in proc.stdout
        os.replace(trail,OUT)
    print(f'Комплект проверен в отдельном каталоге. {OUT.name}, {OUT.stat().st_size:,} байт.')

if __name__=='__main__':
    headings,slides,notes=verify_office()
    verify_pdf(headings,slides,notes)
    if '--quicklook' in sys.argv:quicklook(slides)
    items=files()
    if '--zip' in sys.argv:portable(items)
