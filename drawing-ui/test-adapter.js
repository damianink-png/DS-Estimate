// Verification only: same Svelte sources, real Python engine over a loopback adapter.
// The production application uses Tauri's IPC; this file is never bundled in production.
export async function invoke(cmd,args={}){
  if(cmd==='startup_files')return (await fetch('/api/startup')).json();
  if(cmd!=='engine')throw new Error('Unsupported test command');
  const r=await fetch('/api/engine',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(args.request)});
  const d=await r.json();if(!d.ok)throw new Error(d.error);return d.data;
}
export function getCurrentWindow(){return {onDragDropEvent:async()=>()=>{}}}
export async function open(){return null}
