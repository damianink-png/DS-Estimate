from pathlib import Path
import json
def replace(path,old,new):
    p=Path(path);s=p.read_text(encoding='utf-8')
    if s.count(old)!=1:raise RuntimeError(f'{path}: expected one occurrence: {old[:120]}')
    p.write_text(s.replace(old,new),encoding='utf-8')

replace('bridge.py','import review12 as R12','import review12 as R12\nimport impact13 as I13')
replace('bridge.py',"'version':'0.12.0'","'version':'0.13.0'")
replace('test_bridge.py',"['version']=='0.12.0'","['version']=='0.13.0'")
replace('bridge.py','            hint=R12.technical_hint(c)','            c["impact"]=I13.classify(c)\n            hint=R12.technical_hint(c)')
replace('bridge.py',"R12.review_report(out,data,cache,req.get('reviewed',{}),req.get('comments',{}));return {'path':str(out)}","R12.review_report(out,data,cache,req.get('reviewed',{}),req.get('comments',{}));I13.impact_report(out,data);return {'path':str(out)}")
replace('bridge.py',"write_json(cache/'manifest.json',data);return data","data['identity']=I13.result_identity(data)\n    data['review_restore']=I13.validate_review(data,req.get('review'))\n    write_json(cache/'manifest.json',data);return data")
replace('session10.py',"    state={'schema':1,'spec':spec,'fingerprints':[fingerprint(d['path']) for d in docs]}","""    state={'schema':1,'spec':spec,'fingerprints':[fingerprint(d['path']) for d in docs]}
    review=req.get('review')
    if isinstance(review,dict) and review.get('identity'):
        from impact13 import validate_review
        manifest=Path(cache)/'manifest.json'
        if manifest.is_file():
            result=json.loads(manifest.read_text(encoding='utf-8'))
            valid=validate_review(result,review)
            if valid['restored']:state['review']={'identity':review['identity'],'reviewed':valid['reviewed'],'comments':valid['comments']}""")
replace('session10.py',"    return {'spec':spec}","    return {'spec':spec,**({'review':data['review']} if 'review' in data else {})}")
replace('review12.py',"checked=bool(reviewed.get(k,False)),comment=comment","checked=bool(reviewed.get(k,False)),status='Nieistotna' if reviewed.get(k)=='irrelevant' else 'Sprawdzono' if reviewed.get(k) is True else 'Do sprawdzenia',comment=comment")
replace('review12.py',"'Sprawdzono','Komentarz'","'Sprawdzono','Status','Komentarz'")
replace('review12.py',"'TAK' if e['checked'] else 'NIE',safe_cell(e['comment'])","'TAK' if e['checked'] else 'NIE',e['status'],safe_cell(e['comment'])")
replace('review12.py',"('Sprawdzono' if e['checked'] else 'Do sprawdzenia')","e['status']")

replace('src/App.svelte',"  let displayLayers=$derived","""  let identity=$state(''),pendingReview=$state(null),processFilter=$state('Wszystkie');
  const processes=['Wszystkie','Obróbka skrawaniem','Spawanie','Cięcie / gięcie','Kontrola jakości','Zakupy / przygotowanie','Obróbka cieplna','Malowanie / zabezpieczenia','Dokumentacja','Do oceny'];
  function reviewState(){return {identity,reviewed:$state.snapshot(reviewed),comments:$state.snapshot(comments)}}
  let displayLayers=$derived""")
replace('src/App.svelte',"function invalidate(){comments={};activeChange=-1;","function invalidate(){identity='';comments={};activeChange=-1;processFilter='Wszystkie';")
replace('src/App.svelte',"function clearAreas(){anchors=[[],[]];","function clearAreas(){pendingReview=null;anchors=[[],[]];")
replace('src/App.svelte',"const d=await call('compare',spec());results=d.results;","const d=await call('compare',{...spec(),review:$state.snapshot(pendingReview)});pendingReview=null;identity=d.identity||'';if(d.review_restore?.restored){reviewed=d.review_restore.reviewed;comments=d.review_restore.comments;}results=d.results;")
replace('src/App.svelte',"const d=await call('save_session',{folder,spec:spec()});","const d=await call('save_session',{folder,spec:spec(),review:identity?reviewState():$state.snapshot(pendingReview)});")
replace('src/App.svelte',"const {spec:s}=await call('load_session',{path});","const {spec:s,review:savedReview}=await call('load_session',{path});")
replace('src/App.svelte',"settings={...settings,...s.settings};docs=next;clearAreas();","settings={...settings,...s.settings};docs=next;clearAreas();pendingReview=savedReview||null;")
replace('src/App.svelte',"Przywrócono ustawienia i obszary. Uruchom analizę.","Przywrócono ustawienia i obszary. Uruchom analizę; weryfikacja wróci tylko przy identycznym wyniku.")
replace('src/App.svelte',"&&(!query||[c.type,c.old,c.new].join(' ').toLowerCase().includes(query.toLowerCase()))","&&(processFilter==='Wszystkie'||(processFilter==='Do oceny'?!c.impact?.processes?.length:c.impact?.processes?.includes(processFilter)))&&(!query||[c.type,c.old,c.new,...(c.impact?.categories||[])].join(' ').toLowerCase().includes(query.toLowerCase()))")
replace('src/App.svelte','<input placeholder="Szukaj zmiany…" bind:value={query}/>','''<label class="comment-edit">Możliwy wpływ na produkcję<select aria-label="Proces produkcyjny" bind:value={processFilter}>{#each processes as p}<option value={p}>{p}</option>{/each}</select></label><input placeholder="Szukaj zmiany…" bind:value={query}/>''')
replace('src/App.svelte','<small>{c.technical.label} · Δ {Number(c.technical.delta.toFixed(5))}</small>{/if}','''<small>{c.technical.label} · Δ {Number(c.technical.delta.toFixed(5))}</small>{/if}{#if c.impact?.processes?.length}<small class="process-tag">{c.impact.categories.join(', ')} · {c.impact.processes.join(', ')}</small>{/if}''')
replace('src/App.svelte','<label class="comment-edit">Komentarz do zmiany {activeChange+1}','''<label class="comment-edit">Status zmiany<select aria-label="Status zmiany" value={reviewed[resultIndex+':'+activeChange]==='irrelevant'?'irrelevant':reviewed[resultIndex+':'+activeChange]?'checked':'pending'} onchange={e=>{const v=e.currentTarget.value;reviewed[resultIndex+':'+activeChange]=v==='irrelevant'?'irrelevant':v==='checked';}}><option value="pending">Do sprawdzenia</option><option value="checked">Sprawdzono</option><option value="irrelevant">Nieistotna</option></select></label><label class="comment-edit">Komentarz do zmiany {activeChange+1}''')
replace('src/App.svelte','Sprawdzenia i komentarze eksportowane do PDF i CSV; tylko bieżąca sesja.','Sprawdzenia i komentarze zapisz w sesji lub wyeksportuj do PDF/CSV. Klasyfikacja procesów jest pomocnicza.')
replace('src/App.svelte','<span class="version">0.12 beta</span>','<span class="version">0.13 beta</span>')
with Path('src/style.css').open('a',encoding='utf-8') as f:f.write('\n.process-tag{color:#438ad9!important;white-space:normal!important;overflow-wrap:anywhere}\n')
for path in ('package.json','src-tauri/tauri.conf.json'):
    p=Path(path);d=json.loads(p.read_text(encoding='utf-8'));d['version']='0.13.0';p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
replace('src-tauri/Cargo.toml','version = "0.12.0"','version = "0.13.0"')
p=Path('README.md');s=p.read_text(encoding='utf-8').replace('0.12 beta','0.13 beta',1)
p.write_text(s+"""
## 0.13 beta
- Pomocnicza klasyfikacja zmian oznaczeń technicznych: gwinty, fazy, chropowatość, tolerancje, NDT, obróbka cieplna, powłoki, spoiny, materiały, profile, głębokości, normy. Możliwe procesy produkcyjne i filtry. Nie jest pełną interpretacją geometrii ani norm.
- Status do sprawdzenia/sprawdzono/nieistotna oraz komentarze w sesji; odtwarzanie tylko przy identycznej sygnaturze wyniku i źródeł. Raport wpływu na produkcję CSV i statusy w PDF/CSV. Nigdy automatycznie nie zatwierdza zmian.
""",encoding='utf-8')


replace('engine.py','    return M,float(quality),name',"""    from impact13 import refine_integer_shift
    M,snapped=refine_integer_shift(a,b,M,float(quality))
    if snapped:name+=' + pełna rozdzielczość'
    return M,float(quality),name""")
