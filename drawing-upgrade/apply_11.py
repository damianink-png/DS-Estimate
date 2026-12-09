from pathlib import Path
import json
def replace(path,old,new):
    p=Path(path);s=p.read_text(encoding='utf-8')
    if s.count(old)!=1:raise RuntimeError(f'{path}: expected one occurrence: {old[:100]}')
    p.write_text(s.replace(old,new),encoding='utf-8')

replace('bridge.py','import session10 as S10','import session10 as S10\nimport advisory11 as AD11')
replace('bridge.py',"'version':'0.10.0'","'version':'0.11.0'")
replace('test_bridge.py',"['version']=='0.10.0'","['version']=='0.11.0'")
replace('bridge.py',"hatch=bool(s.get('hatch',False)),thinMm=float(s.get('thinMm',0.)))","hatch=bool(s.get('hatch',False)),thinMm=float(s.get('thinMm',0.)),scanHatch=bool(s.get('scanHatch',False)))")
replace('bridge.py','    layers=S10.layer_specs(res,raster,pairs)',"""    if all(d.kind=='pdf' for d in docs):
        try:
            bom,bomnote=AD11.bom_changes(docs,[int(d.get('page',0)) for d in specs])
            annotations.extend(bom);note+=' '+bomnote
        except Exception as e:note+=' BOM nieodczytany: '+str(e)
    if s['scanHatch']:
        if max(max(im.shape) for im in imgs)>4000:note+=' Filtr skanu pominięty: duży arkusz (limit 4000 px).'
        else:
            try:res.extend(AD11.scan_results(imgs,raster,pairs,ignores,s['tolerance'],max(3,round(s['dpi']*1.5/25.4))))
            except Exception as e:note+=' Filtr skanu niedostępny: '+str(e)
    layers=S10.layer_specs(res,raster,pairs)
    # Filtered scan output does not show the same pixels as unfiltered source layers.
    for i,r in enumerate(res):
        if r.name.startswith('Filtr skanu – '):layers[i]=None""")
replace('src/App.svelte','autoViews:true,hatch:false,thinMm:0','autoViews:true,hatch:false,thinMm:0,scanHatch:false')
replace('src/App.svelte',"  let viewMode=$state('Różnice')","  let expanded=$state(false);\n  function toggleExpanded(){expanded=!expanded}\n  function globalKey(e){if(e.key==='Escape'&&expanded){expanded=false;return;}if(e.target?.matches?.('input,textarea,select,[contenteditable]'))return;if(e.key==='F'&&e.shiftKey&&tab==='Wyniki'&&current){e.preventDefault();toggleExpanded();}}\n  let viewMode=$state('Różnice')")
replace('src/App.svelte','<main class="workspace results-workspace">','<main class="workspace results-workspace" class:expanded>')
replace('src/App.svelte','<div class="view-controls" aria-label="Tryb podglądu">','<div class="view-controls" aria-label="Tryb podglądu"><button class="expand-view" title="Shift+F / Esc" onclick={toggleExpanded}>{expanded?\'↙ Przywróć podgląd\':\'⛶ Maksymalizuj podgląd\'}</button>')
replace('src/App.svelte','split={splitPos} {focus}','split={splitPos} onSplit={v=>splitPos=v} {focus}')
replace('src/App.svelte',' B · {splitPos}%</label>',' B · {Math.round(splitPos)}% <small>Przeciągnij bezpośrednio na arkuszu. Shift / PPM – przesuwanie widoku.</small></label>')
replace('src/App.svelte','<span class="version">0.10 beta</span>','<span class="version">0.11 beta</span>')
replace('src/App.svelte',"['hatch','Filtr prawdopodobnego kreskowania PDF','Osobny wynik; pełne porównanie pozostaje dostępne.']","['hatch','Filtr prawdopodobnego kreskowania PDF','Osobny wynik; pełne porównanie pozostaje dostępne.'],['scanHatch','Pomocniczy filtr kreskowania skanu','Osobny wynik gęstych obszarów. Może ukryć rzeczywistą zmianę; zawsze sprawdź pełny wynik.']")
replace('src/App.svelte','Tabliczka – {annotations.length} możliwych zmian','Tabliczka / BOM – {annotations.length} możliwych zmian')
p=Path('src/App.svelte');s=p.read_text(encoding='utf-8');s=s.replace('</script>','</script>\n<svelte:window onkeydown={globalKey}/>',1);p.write_text(s,encoding='utf-8')
p=Path('src/style.css')
with p.open('a',encoding='utf-8') as f:f.write("""
.results-workspace.expanded{position:fixed;inset:0;z-index:1000;display:grid;grid-template-columns:minmax(0,1fr);padding:10px;background:var(--surface);height:100dvh;width:100vw;box-sizing:border-box}
.results-workspace.expanded .result-side{display:none}
.results-workspace.expanded .drawing-workspace{min-height:0;min-width:0;height:100%;display:flex;flex-direction:column}
.results-workspace.expanded .drawing-card.full{flex:1;min-height:0}
.expand-view{white-space:nowrap;font-size:12px}
""")
for path in ('package.json','src-tauri/tauri.conf.json'):
    p=Path(path);d=json.loads(p.read_text(encoding='utf-8'));d['version']='0.11.0';p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
replace('src-tauri/Cargo.toml','version = "0.10.0"','version = "0.11.0"')
p=Path('README.md');s=p.read_text(encoding='utf-8').replace('0.10 beta','0.11 beta',1)
p.write_text(s+"""
## 0.11 beta
- Suwak: LPM / dotyk bezpośrednio na arkuszu, strzałki klawiatury, Home/End. Shift lub PPM do przesuwania widoku; kółko do zoomu. Maksymalizacja podglądu w obrębie okna programu, Shift+F, Esc. Nie zmienia rozmiaru okna systemowego.
- BOM: pomocniczy odczyt tabel wektorowego PDF z rozpoznawalnym nagłówkiem pozycji i ilości, niejednoznaczne pozycje pomijane. Pełny wynik pozostaje. Nie jest pełną analizą BOM ani odczytem tabel ze skanu.
- Opcjonalny filtr gęstych obszarów rastrowych na podstawie ZGmax (AGPL-3.0), osobny wynik, może ukryć istotne zmiany. Domyślnie wyłączony. Nie wolno używać go jako potwierdzenia zgodności.
- Porównanie różnych formatów pozostaje rastrowe; natywna geometria PDF i CAD nie jest bezpośrednio porównywalna bez kalibracji układów.
""",encoding='utf-8')
