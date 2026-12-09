from pathlib import Path
import json
def replace(path,old,new):
    p=Path(path);s=p.read_text(encoding='utf-8')
    if s.count(old)!=1:raise RuntimeError(f'{path}: expected one occurrence: {old[:120]}')
    p.write_text(s.replace(old,new),encoding='utf-8')

replace('bridge.py','import advisory11 as AD11','import advisory11 as AD11\nimport review12 as R12')
replace('bridge.py',"'version':'0.11.0'","'version':'0.12.0'")
replace('test_bridge.py',"['version']=='0.11.0'","['version']=='0.12.0'")
replace('bridge.py','return dict(a=png(a),b=png(b),width=a.shape[1],height=a.shape[0])','return dict(a=png(a),b=png(b),color=png(R12.colored(a,b)),width=a.shape[1],height=a.shape[0])')
replace('bridge.py','    results=[]\n    for i,r in enumerate(res):','    results=[]\n    for i,r in enumerate(res):\n        for c in r.changes:\n            hint=R12.technical_hint(c)\n            if hint:c["technical"]=hint')
replace('bridge.py',"""+'</html>',encoding='utf-8');return {'path':str(out)}""","""+'</html>',encoding='utf-8')
        R12.review_report(out,data,cache,req.get('reviewed',{}),req.get('comments',{}));return {'path':str(out)}""")
replace('src/App.svelte',"  let expanded=$state(false);","""  let expanded=$state(false),axis=$state('vertical'),blinkMs=$state(650),rotation=$state(0),loupeFactor=$state(2),mini=$state(false),clouds=$state(false),activeChange=$state(-1),comments=$state({});
  let displayLayers=$derived(resultImage?{...(layers||{a:resultImage.src,b:resultImage.src,width:resultImage.width,height:resultImage.height}),diff:resultImage.src}:null);
  function stepChange(dir){if(!changes.length)return;const i=changes.findIndex(c=>c.index===activeChange);selectChange(changes[(i<0?(dir>0?0:changes.length-1):(i+dir+changes.length)%changes.length)]);}
  async function detached(){await task('Otwieranie osobnego okna…',async()=>{if(!layers)layers=await call('result_layers',{index:resultIndex});await invoke('open_detached',{snapshot:{a:layers.b,b:layers.b,width:layers.width,height:layers.height}});status='Osobny widok B. Przenieś go na drugi monitor.';});}
""")
replace('src/App.svelte',"const modes=['Różnice','Obok siebie','Nakładanie','Suwak','Migawka','Stara rewizja','Nowa rewizja'];","const modes=['Różnice','Obok siebie','Nakładanie','Kolorowe','Suwak','Lupa','Migawka','Stara rewizja','Nowa rewizja'];")
replace('src/App.svelte',"color:'#b8861b',label:String(c.index+1)","color:c.index===activeChange?'#2588f2':reviewed[resultIndex+':'+c.index]?'#149c63':'#b8861b',label:String(c.index+1)")
replace('src/App.svelte',"function invalidate(){results=[];resultImage=null;","function invalidate(){comments={};activeChange=-1;results=[];resultImage=null;")
replace('src/App.svelte',"async function showResult(i){resultIndex=i;","async function showResult(i){activeChange=-1;resultIndex=i;")
replace('src/App.svelte',"function selectChange(c){focus=","function selectChange(c){activeChange=c.index;focus=")
replace('src/App.svelte',"const d=await call('export',{folder});","const d=await call('export',{folder,reviewed:$state.snapshot(reviewed),comments:$state.snapshot(comments)});")
replace('src/App.svelte',"if(e.key==='F'&&e.shiftKey&&tab==='Wyniki'&&current){e.preventDefault();toggleExpanded();}","if(tab==='Wyniki'&&current){if(e.key==='F'&&e.shiftKey){e.preventDefault();toggleExpanded();}else if(e.key==='F7'||e.key==='F8'){e.preventDefault();stepChange(e.key==='F8'?1:-1);}}")
replace('src/App.svelte','<article class="panel drawing-card full">{#if viewMode===\'Różnice\'||!layers}<Drawing image={resultImage} marks={resultMarks} {focus} {focusKey}/>{:else}<CompareModes {layers} mode={viewMode} {blend} split={splitPos} onSplit={v=>splitPos=v} {focus} {focusKey} marks={resultMarks} {showMarks}/>{/if}</article>','''<article class="panel drawing-card full">{#if displayLayers}<CompareModes layers={displayLayers} mode={viewMode} {blend} split={splitPos} onSplit={v=>splitPos=v} {axis} {blinkMs} {rotation} {loupeFactor} {mini} {clouds} {focus} {focusKey} marks={resultMarks} {showMarks}/>{/if}</article>''')
replace('src/App.svelte','<label class="toggle"><input type="checkbox" bind:checked={showMarks}/> Oznaczenia</label>','''<label class="toggle"><input type="checkbox" bind:checked={showMarks}/> Oznaczenia</label>
      <div class="view-extra">
        <button disabled={!changes.length} title="F7" onclick={()=>stepChange(-1)}>‹ Poprzednia</button><span>{activeChange<0?'—':activeChange+1} / {current.changes.length}</span><button disabled={!changes.length} title="F8" onclick={()=>stepChange(1)}>Następna ›</button>
        <button onclick={()=>rotation=(rotation+90)%360}>↻ {rotation}°</button><label><input type="checkbox" bind:checked={mini}/> Minimapa</label><label><input type="checkbox" bind:checked={clouds}/> Chmurki</label>
        <button disabled={busy||!current.layer} onclick={detached}>Drugi monitor</button>
        {#if activeChange>=0}<button class:chosen={reviewed[resultIndex+':'+activeChange]} onclick={()=>review(activeChange)}>✓ Sprawdzono</button>{/if}
      </div>
      {#if viewMode==='Suwak'}<label class="range-control">Kierunek <select aria-label="Kierunek suwaka" bind:value={axis}><option value="vertical">Pionowy</option><option value="horizontal">Poziomy</option></select></label>{/if}
      {#if viewMode==='Migawka'}<label class="range-control">Odstęp przełączeń <input aria-label="Szybkość migawki" type="range" min="150" max="2000" step="50" bind:value={blinkMs}/> {blinkMs} ms</label>{/if}
      {#if viewMode==='Lupa'}<label class="range-control">Powiększenie B <input aria-label="Powiększenie lupy" type="range" min="1" max="4" step=".5" bind:value={loupeFactor}/> {loupeFactor}×</label>{/if}''')
replace('src/App.svelte','<small>{c.old||\'—\'} → {c.new||\'—\'}</small>','''<small>{c.old||'—'} → {c.new||'—'}</small>{#if c.technical}<small>{c.technical.label} · Δ {Number(c.technical.delta.toFixed(5))}</small>{/if}''')
replace('src/App.svelte','<button class="primary" disabled={busy} onclick={exportReport}>Eksport raportu</button>','''{#if activeChange>=0}<label class="comment-edit">Komentarz do zmiany {activeChange+1}<textarea maxlength="1000" rows="2" value={comments[resultIndex+':'+activeChange]||''} oninput={e=>comments[resultIndex+':'+activeChange]=e.currentTarget.value}></textarea></label>{/if}<button class="primary" disabled={busy} onclick={exportReport}>Eksport raportu + PDF</button>''')
replace('src/App.svelte','Oznaczenie sprawdzenia nie trafia do raportu.','Sprawdzenia i komentarze eksportowane do PDF i CSV; tylko bieżąca sesja.')
replace('src/App.svelte','<span class="version">0.11 beta</span>','<span class="version">0.12 beta</span>')
with Path('src/style.css').open('a',encoding='utf-8') as f:f.write("""
.view-extra{display:flex;flex-wrap:wrap;align-items:center;gap:6px;flex-basis:100%;font-size:12px}
.view-extra button{padding:5px 8px;font-size:12px}.view-extra label{display:flex;gap:4px;align-items:center}.view-extra button.chosen{color:#149c63;border-color:#149c63}
.comment-edit{display:flex;flex-direction:column;gap:4px;font-size:12px;color:var(--muted)}
.comment-edit textarea{resize:vertical;min-height:40px;border:1px solid var(--line);border-radius:5px;color:inherit;background:var(--surface);padding:6px}
""")
replace('src/main.js',"import App from './App.svelte';","import App from './App.svelte';\nimport Detached from './Detached.svelte';\nimport {getCurrentWindow} from '@tauri-apps/api/window';")
replace('src/main.js',"mount(App,{target:document.getElementById('app')});","let detached=false;try{detached=getCurrentWindow().label==='revision-b';}catch{};mount(detached?Detached:App,{target:document.getElementById('app')});")
replace('src-tauri/src/main.rs','struct Session { dir: tempfile::TempDir, lock: tokio::sync::Mutex<()> }','struct Session { dir: tempfile::TempDir, lock: tokio::sync::Mutex<()> }\nstruct DetachedSnapshot(std::sync::Mutex<Option<Value>>);')
replace('src-tauri/src/main.rs','fn main() {','''#[tauri::command]
async fn open_detached(app: tauri::AppHandle, state: State<'_, DetachedSnapshot>, snapshot: Value) -> Result<(), String> {
    if app.get_webview_window("revision-b").is_some() { return Err("Zamknij poprzednie osobne okno przed otwarciem nowego.".into()); }
    let b=snapshot["b"].as_str().ok_or("Brak obrazu B")?;
    if !b.starts_with("data:image/png;base64,") || b.len()>48_000_000 { return Err("Obraz B jest za duży lub ma niewłaściwy format.".into()); }
    let width=snapshot["width"].as_u64().unwrap_or(0);
    let height=snapshot["height"].as_u64().unwrap_or(0);
    if width==0 || height==0 || width.saturating_mul(height)>120_000_000 { return Err("Nieprawidłowy rozmiar obrazu.".into()); }
    *state.0.lock().map_err(|_|"Błąd stanu okna")?=Some(serde_json::json!({"a":b,"b":b,"width":width,"height":height}));
    tauri::WebviewWindowBuilder::new(&app,"revision-b",tauri::WebviewUrl::App("index.html".into()))
        .title("DS Drawing Compare - rewizja B").inner_size(1050.0,720.0).build().map_err(|e|e.to_string())?;
    Ok(())
}
#[tauri::command]
fn detached_data(state: State<'_, DetachedSnapshot>) -> Result<Value,String> {
    state.0.lock().map_err(|_|"Błąd stanu okna".to_string())?.clone().ok_or("Brak zapisanego widoku.".into())
}
fn main() {''')
replace('src-tauri/src/main.rs','app.manage(Session { dir: tempfile::tempdir()?, lock: tokio::sync::Mutex::new(()) });','app.manage(Session { dir: tempfile::tempdir()?, lock: tokio::sync::Mutex::new(()) }); app.manage(DetachedSnapshot(std::sync::Mutex::new(None)));')
replace('src-tauri/src/main.rs','tauri::generate_handler![engine,startup_files]','tauri::generate_handler![engine,startup_files,open_detached,detached_data]')
p=Path('src-tauri/capabilities/default.json');d=json.loads(p.read_text(encoding='utf-8'));d['windows']=['main','revision-b'];p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
for path in ('package.json','src-tauri/tauri.conf.json'):
    p=Path(path);d=json.loads(p.read_text(encoding='utf-8'));d['version']='0.12.0';p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
replace('src-tauri/Cargo.toml','version = "0.11.0"','version = "0.12.0"')
p=Path('README.md');s=p.read_text(encoding='utf-8').replace('0.11 beta','0.12 beta',1)
p.write_text(s+"""
## 0.12 beta
- Dziewięć trybów podglądu: nowe kolorowe nakładanie i lupa. Kolorowy podgląd pokazuje dokładne maski atramentu wyrównanych obrazów, bez tolerancji, i może różnić się od wyniku analizy.
- Suwak pionowy/poziomy, regulowana migawka i lupa, obrót 90°, minimapa, chmurki, nawigacja F7/F8. Wszystko bez zmiany geometrii analizy. Suwak obraca się wraz z arkuszem.
- Osobne okno B (migawka z chwili otwarcia, niezależny zoom; nie synchronizuje na żywo). Przenieś na drugi monitor.
- Weryfikacja zmian i komentarze z bieżącej sesji eksportowane do CSV i PDF. Raport PDF jest rastrowym podglądem z adnotacjami, nie oryginałem produkcyjnym.
- Podpowiedzi zmian wartości jawnych opisów średnicy/promienia/Ra/spoin. Nie są rozpoznaniem geometrii otworu ani interpretacją graficznych symboli.
""",encoding='utf-8')

replace('bridge.py',"    if s['scanHatch']:", """    if all(d.kind=='cad' for d in docs):
        try:
            circles,cnote=R12.circle_changes(docs,[int(d.get('page',0)) for d in specs],s['vectorTolerance'])
            annotations.extend(circles)
            if cnote:note+=' '+cnote
        except Exception as e:note+=' Okręgi CAD nieodczytane: '+str(e)
    if s['scanHatch']:""")
replace('src/App.svelte','Tabliczka / BOM – {annotations.length} możliwych zmian','Dane techniczne / BOM – {annotations.length} możliwych zmian')
