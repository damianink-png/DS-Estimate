from pathlib import Path
import json
def replace(path,old,new):
    p=Path(path);s=p.read_text(encoding='utf-8')
    if s.count(old)!=1:raise RuntimeError(f'{path}: expected one occurrence: {old[:120]}')
    p.write_text(s.replace(old,new),encoding='utf-8')

replace('bridge.py','import series15 as S15','import series15 as S15\nimport detail16 as D16')
replace('bridge.py',"'version':'0.15.0'","'version':'0.16.0'")
replace('test_bridge.py',"['version']=='0.15.0'","['version']=='0.16.0'")
replace('bridge.py',"    if op=='result_layers':",'''    if op=='source_detail':
        data=read_json(cache/'manifest.json')
        return D16.details(data,int(req['index']),req['region'],str(req.get('mode','vector')))
    if op=='result_layers':''')
replace('bridge.py',"despeckle=bool(s.get('despeckle',False)))","despeckle=bool(s.get('despeckle',False)),gpuCheck=bool(s.get('gpuCheck',False)),symbolCheck=bool(s.get('symbolCheck',True)))")
replace('bridge.py',"common=dict(allow_scale=s['scale'],tolerance=s['tolerance'],min_pixels=s['noise'])","common=dict(allow_scale=s['scale'],tolerance=s['tolerance'],min_pixels=s['noise'],gpu_check=s['gpuCheck'])")
replace('bridge.py',"    layers=S10.layer_specs(res,raster,pairs)","""    if s['symbolCheck'] and all(d.kind in ('pdf','cad') for d in docs):
        try:
            sr,snote=D16.symbol_changes(docs,[int(d.get('page',0)) for d in specs]);annotations.extend(sr);note+=' '+snote
        except Exception as e:note+=' Symbole nieocenione: '+str(e)
    layers=S10.layer_specs(res,raster,pairs)""")
replace('engine.py','mask_b=(),allow_scale=False,manual=None):','mask_b=(),allow_scale=False,manual=None,gpu_check=False):')
replace('engine.py','    elif tolerance==1:\n        k=cv2.getStructuringElement',"""    elif tolerance==1 and gpu_check:
        from accel16 import verify_opencl
        add,rem,gpu_note=verify_opencl(ia,ib);method+=' • '+gpu_note
    elif tolerance==1:
        k=cv2.getStructuringElement""")

replace('src/App.svelte','despeckle:false','despeckle:false,gpuCheck:false,symbolCheck:true')
replace('src/App.svelte',"  let displayLayers=$derived","""  let detail=$state(null),detailZoom=$state(1);
  async function sourceDetail(mode){
    if(!current?.layer)return;
    const rect=focus||[0,0,current.width,current.height];
    const pad=Math.max(15,Math.round(Math.max(rect[2]-rect[0],rect[3]-rect[1])*.15));
    const region=focus?[Math.max(0,rect[0]-pad),Math.max(0,rect[1]-pad),Math.min(current.width,rect[2]+pad),Math.min(current.height,rect[3]+pad)]:rect;
    await task('Renderowanie fragmentów źródłowych…',async()=>{detail=await call('source_detail',{index:resultIndex,region,mode});detailZoom=1;status=detail.note;});
  }
  let displayLayers=$derived""")
replace('src/App.svelte',"function invalidate(){identity='';","function invalidate(){detail=null;identity='';")
replace('src/App.svelte',"async function showResult(i){activeChange=-1;","async function showResult(i){detail=null;activeChange=-1;")
replace('src/App.svelte',"if(e.key==='Escape'&&expanded)","if(e.key==='Escape'&&detail){detail=null;return;}if(e.key==='Escape'&&expanded)")
replace('src/App.svelte','<button disabled={busy||!current.layer} onclick={detached}>Drugi monitor</button>','''<button disabled={busy||!current.layer} onclick={detached}>Drugi monitor</button>
        <button disabled={busy||!current.layer} onclick={()=>sourceDetail('vector')} title="Wektory oryginalnego PDF lub ścieżki CAD w osobnym podglądzie">Wektory źródłowe</button>
        <button disabled={busy||!current.layer} onclick={()=>sourceDetail('tile')} title="Renderowanie fragmentu PDF przy większym DPI">Detal HD</button>''')
replace('src/App.svelte','<svelte:window onkeydown={globalKey}/>','''<svelte:window onkeydown={globalKey}/>
{#if detail}
  <section class="source-detail" role="dialog" aria-modal="true" aria-label="Fragmenty źródłowe">
    <div class="detail-toolbar"><b>Fragmenty źródłowe A / B</b><span>Oryginalna orientacja i skala</span><button onclick={()=>detailZoom=Math.max(1,detailZoom/1.5)}>−</button><button onclick={()=>detailZoom=1}>{Math.round(detailZoom*100)}%</button><button onclick={()=>detailZoom=Math.min(8,detailZoom*1.5)}>＋</button><button onclick={()=>detail=null}>Zamknij · Esc</button></div>
    <div class="detail-panes">{#each [detail.a,detail.b] as d,i}<div class="detail-side"><b>{i?'B · Nowa rewizja':'A · Stara rewizja'}</b><small>{d.note}</small><div class="detail-scroll">{#if d.src}<img src={d.src} alt={i?'Źródło B':'Źródło A'} style:width={detailZoom*100+'%'}/>{:else}<p>Brak dostępnego fragmentu.</p>{/if}</div></div>{/each}</div>
    <small>{detail.note}</small>
  </section>
{/if}''')
replace('src/App.svelte',"['despeckle','Pomocnicze oczyszczanie skanu','Usuwa izolowane komponenty 1–2 px tylko w dodatkowym wyniku. Może ukryć drobne oznaczenia.']","['despeckle','Pomocnicze oczyszczanie skanu','Usuwa izolowane komponenty 1–2 px tylko w dodatkowym wyniku. Może ukryć drobne oznaczenia.'],['symbolCheck','Pomocniczy odczyt symboli technicznych','Ramki i glify tolerancji, natywne obiekty CAD, trójkątne ścieżki spoin przy a/z. Wymaga ręcznej weryfikacji.'],['gpuCheck','Test OpenCL GPU','Eksperymentalna walidacja masek dla tolerancji 1 px. Wynik CPU jest zawsze zachowany.']")
replace('src/App.svelte','<span class="version">0.15 beta</span>','<span class="version">0.16 beta</span>')
with Path('src/style.css').open('a',encoding='utf-8') as f:f.write("""
.source-detail{position:fixed;inset:0;z-index:3000;background:var(--surface);color:var(--text);display:flex;flex-direction:column;gap:8px;padding:12px;box-sizing:border-box}
.detail-toolbar{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.detail-toolbar span{margin-right:auto;font-size:12px;color:var(--muted)}
.detail-panes{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;min-height:0;flex:1}
.detail-side{display:flex;flex-direction:column;gap:6px;min-height:0;min-width:0;border:1px solid var(--line);padding:8px;border-radius:6px}.detail-side small,.source-detail>small{font-size:12px;color:var(--muted)}
.detail-scroll{overflow:auto;min-height:0;flex:1;background:white;color:#444}.detail-scroll img{display:block;max-width:none;height:auto}
""")
for path in ('package.json','src-tauri/tauri.conf.json'):
    p=Path(path);d=json.loads(p.read_text(encoding='utf-8'));d['version']='0.16.0';p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
replace('src-tauri/Cargo.toml','version = "0.15.0"','version = "0.16.0"')
p=Path('README.md');s=p.read_text(encoding='utf-8').replace('0.15 beta','0.16 beta',1)
p.write_text(s+"""
## 0.16 beta
- Osobny podgląd fragmentów źródłowych A/B, powiązany z wybraną zmianą. PDF: SVG z oryginalnymi ścieżkami i glifami, odfiltrowane aktywne/obce odwołania, awaryjnie PNG. Detal HD: bezpośrednio renderowany fragment PDF do 1200 DPI / ok. 2048 px. Widok źródłowy, nie wyrównany overlay. CAD: SVG odcinków i aproksymowanych krzywych (bez pełnej teksturacji/tekstów/stylów), nadal wymaga zwykłego renderowania CAD dla transformacji. Pełna analiza raster nadal korzysta z całych arkuszy.
- Pomocnicza identyfikacja jawnych ramek z glifem GD&T, natywnych obiektów TOLERANCE i nazwanych bloków spoin w CAD oraz trójkątnych ścieżek w pobliżu opisów a/z w PDF. Nie jest pełną interpretacją symboli ani ich powiązań z detalami. Nie ukrywa zmian.
- Opcjonalny test OpenCL: sprawdzenie urządzenia GPU i zgodności masek dla tolerancji 1 px, porównanie czasów z CPU; wynik CPU jest referencyjny. Bez gwarancji przyspieszenia, domyślnie wyłączony.
""",encoding='utf-8')


replace('bridge.py',"    if op=='source_detail':",'''    if op=='hd_compare':
        return D16.hd_compare(read_json(cache/'manifest.json'),int(req.get('dpi',400)),int(req.get('tolerance',1)))
    if op=='source_detail':''')
replace('src/App.svelte','let detail=$state(null),detailZoom=$state(1);','''let detail=$state(null),detailZoom=$state(1),hd=$state(null),hdDpi=$state(400),hdOpen=$state(false);
  async function runHD(){await task('Analiza HD kafelkami…',async()=>{hd=await call('hd_compare',{dpi:Number(hdDpi),tolerance:settings.tolerance});status=hd.note;});}
''')
replace('src/App.svelte',"function invalidate(){detail=null;","function invalidate(){detail=null;hd=null;hdOpen=false;")
replace('src/App.svelte',"if(e.key==='Escape'&&detail)","if(e.key==='Escape'&&hdOpen){hdOpen=false;return;}if(e.key==='Escape'&&detail)")
replace('src/App.svelte',">Detal HD</button>",'''>Detal HD</button><button disabled={busy||!docs.every(d=>d?.kind==='pdf')} onclick={()=>hdOpen=true}>Analiza HD</button>''')
replace('src/App.svelte','{#if detail}\n  <section class="source-detail"', '''{#if hdOpen}
  <section class="source-detail" role="dialog" aria-modal="true" aria-label="Analiza HD całego PDF">
    <div class="detail-toolbar"><b>Analiza HD całego PDF</b><span>Bez wyrównania arkuszy</span><button onclick={()=>hdOpen=false}>Zamknij · Esc</button></div>
    <p>Porównywanie równych formatów stron bez wyrównania, par rzutów i masek. Dodatkowy wynik niezależny od analizy głównej.</p>
    <label>Rozdzielczość <select aria-label="DPI analizy HD" bind:value={hdDpi} disabled={busy}><option value={200}>200 DPI</option><option value={300}>300 DPI</option><option value={400}>400 DPI</option><option value={600}>600 DPI</option></select></label>
    <button class="primary" disabled={busy} onclick={runHD}>Oblicz różnice kafelkami</button>
    {#if hd}<p>{hd.width} × {hd.height} px · {hd.dpi} DPI · {hd.changedTiles} / {hd.tiles} zmienionych kafelków</p><p>Dodano: {hd.added} px · Usunięto: {hd.removed} px</p><div class="hd-rows">{#each hd.rows as r}<div class="setting"><span>X {r.x}, Y {r.y} · {r.width} × {r.height} px</span><span>+{r.added} / −{r.removed}</span></div>{/each}</div><small>{hd.note}</small>{/if}
  </section>
{/if}
{#if detail}
  <section class="source-detail"''')
with Path('src/style.css').open('a',encoding='utf-8') as f:f.write('\n.hd-rows{overflow:auto;min-height:0;flex:1}.source-detail p{margin:4px 0}\n')
with Path('README.md').open('a',encoding='utf-8') as f:f.write('\n- Analiza HD całych równych stron PDF bez wyrównania, do 150 mln pikseli, 200–600 DPI. Natywne renderowanie kafelków z halo i liczenie rdzeni. Osobny wynik, bez masek i par rzutów, nie zastępuje zwykłego porównania.\n')


replace('bridge.py',"""    elif s['vector'] and {d.kind for d in docs}=={'pdf','cad'}:
        if pairs or any(ignores):note='Mieszane PDF/CAD: odcinki dostępne dla całego arkusza, bez masek i par rzutów. Pozostawiono pełny raster.'
        else:
            try:
                mr,note=M14.mixed_compare(docs,[int(d.get('page',0)) for d in specs],imgs,raster[0],s['dpi'],s['vectorTolerance']);res.append(mr)
                try:
                    cr,cnote=M14.mixed_compare(docs,[int(d.get('page',0)) for d in specs],imgs,raster[0],s['dpi'],s['vectorTolerance'],curves=True);res.append(cr);note+=' '+cnote
                except Exception as e:note+=' Krzywe nieporównane: '+str(e)
            except Exception as e:note='Nie wykonano porównania odcinków PDF/CAD: '+str(e)""","""    elif s['vector'] and {d.kind for d in docs}=={'pdf','cad'}:
        note=''
        if pairs or any(ignores):note='Mieszane PDF/CAD: porównanie wektorowe tylko wewnątrz jawnych par rzutów. Poza nimi pozostawiono pełny raster. '
        try:
            pages=[int(d.get('page',0)) for d in specs]
            prepared=M14.prepare_items(docs,pages,imgs,s['dpi'])
            tasks=list(zip(raster[1:],pairs)) if pairs else [(raster[0],None)] if not any(ignores) else []
            for rr,region in tasks:
                for curves in (False,True):
                    try:
                        result,n=M14.mixed_compare(docs,pages,imgs,rr,s['dpi'],s['vectorTolerance'],curves=curves,region=region,prepared=prepared);res.append(result);note+=' '+n
                    except Exception as e:note+=' '+rr.name+': '+str(e)
        except Exception as e:note+=' Nie wykonano porównania PDF/CAD: '+str(e)""")
with Path('README.md').open('a',encoding='utf-8') as f:f.write('\n- Mieszane PDF/CAD: odcinki i ścieżki także dla ręcznie potwierdzonych par rzutów. Niskie pokrycie jest sygnalizowane w każdym wyniku; porównanie poza parami/maskami pozostaje rastrowe.\n')
