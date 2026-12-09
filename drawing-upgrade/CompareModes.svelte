<script>
  import { onMount } from 'svelte';
  let { layers, mode='Obok siebie', blend=50, split=50, onSplit=null, focus=null, focusKey=0, marks=[], showMarks=true }=$props();
  let W=$derived(layers?.width||1),H=$derived(layers?.height||1);
  let zoom=$state(1),cx=$state(0),cy=$state(0),drag=$state(null),newFrame=$state(false);
  let vb=$derived(cx-W/zoom/2+' '+(cy-H/zoom/2)+' '+W/zoom+' '+H/zoom);
  const uid=$props.id();
  const clipId=uid+'-wipe';
  $effect(()=>{layers;zoom=1;cx=W/2;cy=H/2;drag=null;});
  $effect(()=>{focusKey;if(focus){let [x,y,u,v]=focus;zoom=Math.max(1,Math.min(20,.65*Math.min(W/Math.max(1,u-x),H/Math.max(1,v-y))));cx=(x+u)/2;cy=(y+v)/2;}});
  $effect(()=>{if(mode!=='Migawka'){newFrame=false;return;}const timer=setInterval(()=>newFrame=!newFrame,650);return ()=>clearInterval(timer);});
  function fit(){zoom=1;cx=W/2;cy=H/2}
  function pos(e){const m=e.currentTarget.getScreenCTM();if(!m)return [cx,cy];const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(m.inverse());return [p.x,p.y]}
  function changeZoom(f,p=[cx,cy]){const old=zoom;zoom=Math.max(1,Math.min(25,zoom*f));cx=p[0]-(p[0]-cx)*old/zoom;cy=p[1]-(p[1]-cy)*old/zoom;if(zoom===1)fit();}
  function wheel(e){e.preventDefault();changeZoom(e.deltaY<0?1.18:1/1.18,pos(e))}
  function setSplit(e){onSplit?.(Math.round(Math.max(0,Math.min(100,pos(e)[0]/W*100))*10)/10)}
  function down(e){if(e.button!==0&&e.button!==1&&e.button!==2)return;const m=e.currentTarget.getScreenCTM();if(!m)return;if(mode==='Suwak'&&e.button===0&&!e.shiftKey){drag={kind:'split'};setSplit(e)}else{drag={kind:'pan',x:e.clientX,y:e.clientY,cx,cy,s:m.a}}e.currentTarget.setPointerCapture(e.pointerId);e.preventDefault()}
  function move(e){if(drag?.kind==='split'){setSplit(e)}else if(drag){cx=drag.cx-(e.clientX-drag.x)/drag.s;cy=drag.cy-(e.clientY-drag.y)/drag.s}}
  function up(){drag=null}
  function key(e){if(mode==='Suwak'&&['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){e.preventDefault();onSplit?.(e.key==='Home'?0:e.key==='End'?100:Math.max(0,Math.min(100,split+(e.key==='ArrowRight'?1:-1)*(e.shiftKey?10:1))));return;}if(e.key==='+'||e.key==='='){e.preventDefault();changeZoom(1.3)}else if(e.key==='-'){e.preventDefault();changeZoom(1/1.3)}else if(e.key==='0')fit();}
  let panes=$derived(mode==='Obok siebie'?[{label:'A · Stara rewizja',src:layers.a},{label:'B · Nowa rewizja',src:layers.b}]:[{label:mode==='Migawka'?(newFrame?'B · Nowa rewizja':'A · Stara rewizja'):mode,src:mode==='Nowa rewizja'||(mode==='Migawka'&&newFrame)?layers.b:layers.a}]);
</script>
<div class="comparison-view" class:double={mode==='Obok siebie'}>
  {#each panes as p,i}
    <section class="compare-pane">
      <div class="compare-label">{p.label}</div>
      <svg class:wipe={mode==='Suwak'} viewBox={vb} role={mode==='Suwak'?'slider':'application'} aria-valuemin={mode==='Suwak'?0:undefined} aria-valuemax={mode==='Suwak'?100:undefined} aria-valuenow={mode==='Suwak'?split:undefined} aria-label={mode==='Suwak'?'Granica rewizji na arkuszu':p.label} tabindex="0" onpointerdown={down} onpointermove={move} onpointerup={up} onpointercancel={up} onwheel={wheel} onkeydown={key} oncontextmenu={e=>e.preventDefault()}>
        <image href={p.src} x="0" y="0" width={W} height={H}/>
        {#if mode==='Nakładanie'}
          <image href={layers.b} x="0" y="0" width={W} height={H} opacity={blend/100}/>
        {:else if mode==='Suwak'}
          <defs><clipPath id={clipId}><rect x={W*split/100} y="0" width={W*(1-split/100)} height={H}/></clipPath></defs>
          <image href={layers.b} x="0" y="0" width={W} height={H} clip-path={'url(#'+clipId+')'}/>
          <line x1={W*split/100} x2={W*split/100} y1={Math.max(0,cy-H/zoom/2)} y2={Math.min(H,cy+H/zoom/2)} stroke="#2588f2" stroke-width="2.5" vector-effect="non-scaling-stroke"/>
          <g transform={`translate(${W*split/100} ${Math.max(0,Math.min(H,cy))})`} pointer-events="none"><circle r={Math.max(1,W/zoom/65)} fill="#2588f2" stroke="white" vector-effect="non-scaling-stroke"/><path d={`M ${-W/zoom/95} 0 l ${W/zoom/190} ${-W/zoom/190} m ${-W/zoom/190} ${W/zoom/190} l ${W/zoom/190} ${W/zoom/190} M ${W/zoom/95} 0 l ${-W/zoom/190} ${-W/zoom/190} m ${W/zoom/190} ${W/zoom/190} l ${-W/zoom/190} ${W/zoom/190}`} stroke="white" stroke-width="1.5" fill="none" vector-effect="non-scaling-stroke"/></g>
        {/if}
        {#if showMarks}
          {#each marks as mark}
            <rect x={mark.rect[0]} y={mark.rect[1]} width={mark.rect[2]-mark.rect[0]} height={mark.rect[3]-mark.rect[1]} rx={Math.max(1,Math.min(7,W/180/zoom))} fill="none" stroke={mark.color} stroke-width="2" stroke-dasharray="6 4" vector-effect="non-scaling-stroke"/>
          {/each}
        {/if}
      </svg>
    </section>
  {/each}
  <div class="compare-zoom zoom"><button title="Pomniejsz" onclick={()=>changeZoom(1/1.3)}>−</button><button onclick={fit} title="Dopasuj do okna">{Math.round(zoom*100)}%</button><button title="Powiększ" onclick={()=>changeZoom(1.3)}>＋</button></div>
</div>
<style>
  .comparison-view{position:relative;display:grid;grid-template-columns:minmax(0,1fr);flex:1;min-height:0;gap:1px;background:var(--line)}
  .comparison-view.double{grid-template-columns:repeat(2,minmax(0,1fr))}
  .compare-pane{display:flex;min-width:0;min-height:0;flex-direction:column;background:var(--canvas)}
  .compare-label{color:var(--muted);background:var(--surface);padding:10px 14px;border-bottom:1px solid var(--line);font-size:12px}
  svg{display:block;width:100%;height:100%;flex:1;min-height:0;touch-action:none;user-select:none;cursor:grab}
  svg:active{cursor:grabbing}
  svg.wipe{cursor:ew-resize} svg.wipe:active{cursor:ew-resize}
  .compare-zoom{z-index:2}
</style>
