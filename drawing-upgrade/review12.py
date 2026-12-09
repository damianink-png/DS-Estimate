"""0.12 non-destructive display layers, technical hints and review report."""
import csv,math,re
from pathlib import Path
import numpy as np
import engine as E

def colored(a,b):
    if a.shape!=b.shape:raise ValueError('Warstwy mają różne rozmiary.')
    A=E.ink(a).astype(bool);B=E.ink(b).astype(bool)
    out=np.full((*a.shape,3),255,np.uint8)
    out[A&B]=(105,105,105);out[A&~B]=(225,70,42);out[B&~A]=(25,90,220)
    return out

def technical_hint(c):
    """Only explicit paired annotations. A diameter label is not proof of a hole."""
    a,b=c.get('old',''),c.get('new','')
    if not isinstance(a,str) or not isinstance(b,str) or not a or not b:return None
    def val(t,rx):
        m=re.fullmatch(rx,t.strip(),re.I)
        return float(m.group(1).replace(',','.')) if m else None
    num=r'([0-9]+(?:[.,][0-9]+)?)'
    for label,rx in [('średnicy (opis)',r'(?:Ø|⌀|%%c)\s*'+num+r'(?:\s*[Hh]\d+)?'),('promienia (opis)',r'R\s*'+num),('chropowatości (Ra)',r'Ra\s*'+num),('spoiny (a / z)',r'[az]\s*'+num)]:
        x,y=val(a,rx),val(b,rx)
        if x is not None and y is not None and x!=y:
            if label.startswith('spoiny') and a.strip()[0].casefold()!=b.strip()[0].casefold():continue
            return dict(label='Możliwa zmiana '+label,delta=y-x,old=x,new=y,advisory=True)
    return None

def review_entries(data,reviewed,comments):
    out=[]
    for i,r in enumerate(data['results']):
        for j,c in enumerate(r['changes']):
            k=f'{i}:{j}'
            comment=str(comments.get(k,'')).strip()[:1000]
            out.append(dict(result=i,index=j,name=r['name'],type=c['type'],checked=bool(reviewed.get(k,False)),comment=comment))
    return out

def review_report(out,data,cache,reviewed,comments):
    import pymupdf as fitz
    import csv
    from advanced import safe_cell
    from matplotlib import font_manager
    entries=review_entries(data,reviewed,comments)
    with (out/'weryfikacja.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,delimiter=';');w.writerow(['Wynik','Nr','Rodzaj','Sprawdzono','Komentarz'])
        for e in entries:w.writerow([safe_cell(e['name']),e['index']+1,safe_cell(e['type']),'TAK' if e['checked'] else 'NIE',safe_cell(e['comment'])])
    font=str(font_manager.findfont('DejaVu Sans'))
    pdf=fitz.open()
    for i,r in enumerate(data['results']):
        pg=pdf.new_page(width=842,height=595);pg.insert_font(fontname='DSFont',fontfile=font)
        pg.insert_text((24,26),f'{i+1}. {r["name"][:100]}',fontname='DSFont',fontsize=13)
        pg.insert_text((24,44),'Podgląd zmian – nie jest zatwierdzonym rysunkiem produkcyjnym.',fontname='DSFont',fontsize=9)
        z=min(794/max(1,r['width']),500/max(1,r['height']));x=(842-r['width']*z)/2;y=65+(500-r['height']*z)/2
        pg.insert_image(fitz.Rect(x,y,x+r['width']*z,y+r['height']*z),filename=str(cache/f'result_{i}.png'))
        for e in (v for v in entries if v['result']==i):
            c=r['changes'][e['index']];box=fitz.Rect(x+c['x']*z,y+c['y']*z,x+(c['x']+c['w'])*z,y+(c['y']+c['h'])*z)
            if box.is_empty:continue
            ann=pg.add_rect_annot(box)
            ann.set_colors(stroke=(.13,.55,.3) if e['checked'] else (.75,.52,.06))
            ann.set_border(width=.9,dashes=[3,2]);ann.set_info(title=f'Zmiana {e["index"]+1}',content=e['type']+'\n'+('Sprawdzono' if e['checked'] else 'Do sprawdzenia')+'\n'+e['comment']);ann.update()
        pg.insert_text((24,582),f'Wynik {i+1}/{len(data["results"])} | komentarze dostępne w adnotacjach i CSV.',fontname='DSFont',fontsize=9)
    if not len(pdf):pdf.new_page()
    pdf.save(out/'raport_zmian.pdf',deflate=True);pdf.close()
