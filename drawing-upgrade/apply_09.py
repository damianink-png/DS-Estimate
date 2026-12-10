"""Apply 0.9 changes after the 0.8 upgrade."""
from pathlib import Path
import json

def replace(path,old,new):
    p=Path(path);s=p.read_text(encoding='utf-8')
    if s.count(old)!=1:raise RuntimeError(f'{path}: expected one matching fragment: {old[:100]}')
    p.write_text(s.replace(old,new),encoding='utf-8')

replace('bridge.py','VE.category=ADV.category','import refine as REF\nADV.category=REF.category\nVE.category=REF.category')
replace('bridge.py',"ocrLang=str(s.get('ocrLang','pol+eng+deu+fra')))","ocrLang=str(s.get('ocrLang','pol+eng+deu+fra')),hatch=bool(s.get('hatch',False)),thinMm=float(s.get('thinMm',0.)))")
replace('bridge.py',"    s=settings(req)\n","    s=settings(req)\n    if not 0<=s['thinMm']<=.5:raise ValueError('Grubość linii: dopuszczalne 0–0,5 mm.')\n")
replace('bridge.py',"""    if s['ocr']:
""","""    if s['hatch'] or s['thinMm']>0:
        if all(d.kind=='pdf' for d in docs):
            try:
                fr,fn=REF.filtered_pdf(docs,[int(d.get('page',0)) for d in specs],imgs,raster,pairs,ignores,s['vectorTolerance'],s['thinMm'],s['hatch'])
                res.extend(fr);note+=' '+fn
            except Exception as e:note+=' Filtry PDF niedostępne: '+str(e)
        else:note+=' Filtry grubości i kreskowania: dostępne dla wektorowego PDF; raster i CAD zachowano bez zmian.'
    if s['ocr']:
""")
replace('bridge.py',"'version':'0.8.0'","'version':'0.9.0'")
replace('test_bridge.py',"['version']=='0.8.0'","['version']=='0.9.0'")

replace('advanced.py','    return items,mm,unsupported,nonplanar','    from refine import dimension_items\n    items.extend(dimension_items(drawing,lay,scale))\n    return items,mm,unsupported,nonplanar')
# CAD matching tolerance for paths is geometric; text is always kept.
# Improve technical categorization for callers using ADV.category directly.
replace('advanced.py','def category(a,b):','def _legacy_category(a,b):')
replace('advanced.py','def cad_items(doc,page,drawing=None):','from refine import category\n\ndef cad_items(doc,page,drawing=None):')
replace('engine.py',"    quality,name,M=best; M=M.copy(); M[:,2]/=scale", """    # Extra rigid residual candidate, never accept unless independently better.
    # No extra interpolation during final comparison; compose the two transforms.
    if .45<=best[0]<.995:
        from refine import ecc_candidate
        refined=ecc_candidate(A0,B,best[2],shape,allow_scale)
        if refined is not None:
            q=score(refined)
            if q>best[0]+.008:best=(q,best[1]+' + ECC',refined)
    quality,name,M=best; M=M.copy(); M[:,2]/=scale""")
# A scale-free search should find right-angle rotated crops too.
replace('engine.py',"""        t=cv2.resize(A,None,fx=f,fy=f,interpolation=cv2.INTER_AREA if f<1 else cv2.INTER_LINEAR); h,w=t.shape
        if min(h,w)<8 or h>B.shape[0] or w>B.shape[1] or t.std()<.01: continue
        r=cv2.matchTemplate(B,t,cv2.TM_CCOEFF_NORMED); _,v,_,(x,y)=cv2.minMaxLoc(r); candidates.append((v,x,y,w,h)); r[max(0,y-h//2):y+h//2+1,max(0,x-w//2):x+w//2+1]=-1; _,v2,_,(x2,y2)=cv2.minMaxLoc(r); candidates.append((v2,x2,y2,w,h))""","""        for k in range(4):
            t=cv2.resize(np.ascontiguousarray(np.rot90(A,k)),None,fx=f,fy=f,interpolation=cv2.INTER_AREA if f<1 else cv2.INTER_LINEAR); h,w=t.shape
            if min(h,w)<8 or h>B.shape[0] or w>B.shape[1] or t.std()<.01: continue
            r=cv2.matchTemplate(B,t,cv2.TM_CCOEFF_NORMED); r=np.nan_to_num(r,nan=-1.,posinf=-1.,neginf=-1.)
            _,v,_,(x,y)=cv2.minMaxLoc(r); candidates.append((v,x,y,w,h)); r[max(0,y-h//2):y+h//2+1,max(0,x-w//2):x+w//2+1]=-1; _,v2,_,(x2,y2)=cv2.minMaxLoc(r); candidates.append((v2,x2,y2,w,h))""")

replace('src/App.svelte',"autoViews:true","autoViews:true,hatch:false,thinMm:0")
replace('src/App.svelte','<span class="version">0.8 beta</span>','<span class="version">0.9 beta</span>')
replace('src/App.svelte',"['ocr','OCR offline','Dodatkowa analiza tekstu ze skanów. Wymaga Tesseract.']","['ocr','OCR offline','Dodatkowa analiza tekstu ze skanów. Wymaga Tesseract.'],['hatch','Filtr prawdopodobnego kreskowania PDF','Osobny wynik; pełne porównanie pozostaje dostępne.']")
replace('src/App.svelte','<div class="setting"><div><b>Język OCR</b>','''<div class="setting"><div><b>Filtr cienkich linii PDF</b><small>mm na papierze, 0 = wyłączony. Tylko dodatkowy wynik; może pominąć oznaczenia.</small></div><input type="number" min="0" max="0.5" step="0.05" value={settings.thinMm} disabled={busy} onchange={e=>changeSetting('thinMm',+e.currentTarget.value)}/></div><div class="setting"><div><b>Język OCR</b>''')
replace('src/App.svelte',"['Wszystkie','Dodane','Usunięte','Tekst','Do sprawdzenia']","['Wszystkie','Dodane','Usunięte','Tekst','Wymiary / tolerancje','Spoiny / materiał','Do sprawdzenia']")
replace('src/App.svelte',"(filter==='Tekst'&&('old' in c||'new' in c))","(filter==='Tekst'&&Boolean(c.old||c.new))||(filter==='Wymiary / tolerancje'&&/wymiar|tolerancj|pasowanie/i.test(c.type))||(filter==='Spoiny / materiał'&&/spoin|materiał|chropowatość/i.test(c.type))")
for path in ('package.json','src-tauri/tauri.conf.json'):
    p=Path(path);d=json.loads(p.read_text(encoding='utf-8'));d['version']='0.9.0';p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
replace('src-tauri/Cargo.toml','version = "0.8.0"','version = "0.9.0"')
p=Path('README.md')
s=p.read_text(encoding='utf-8').replace('0.8 beta','0.9 beta',1)
p.write_text(s+"""
## Uzupełnienia 0.9
- Rygorystycznie kontrolowane dopasowanie ECC (ruch sztywny, bez odkształcenia), inspirowane algorytmem ZGmax diffcore.align_global. Kandydat musi poprawić dwukierunkową ocenę dopasowania.
- Wyszukiwanie zaznaczonego rzutu w czterech orientacjach (bez zmiany skali domyślnie).
- Opcjonalne filtry wektorowych PDF: okresowe rodziny cienkich ukośnych linii oraz ustawiana grubość linii w mm na papierze. Pełny wynik zachowano, nie używać filtrowanego wyniku do potwierdzenia zgodności.
- Dodatkowy odczyt wartości i jawnego tekstu obiektów DIMENSION w CAD, lepsza klasyfikacja oznaczeń tekstowych. Graficzne symbole spawalnicze i ramki tolerancji nie są automatycznie interpretowane w całości.
- Filtry listy zmian technicznych. Wektory CAD i skany nie są objęte filtrem grubości PDF.
- Konwerter LibreDWG: weryfikowane binaria oraz odpowiadające źródła wydania 0.15; kompilacja nie jest publikowana, jeżeli konwerter lub test DWG nie przejdzie.
- Kod źródłowy, pliki licencyjne i testy w paczce. Bezpośredni benchmark na dokumentacji produkcyjnej pozostaje do wykonania.
""",encoding='utf-8')
print('Applied 0.9 refinements.')
