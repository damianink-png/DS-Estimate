<script>
  let {layers,mode='Obok siebie',blend=50,split=50,onSplit=null,axis='vertical',blinkMs=650,rotation=0,loupeFactor=2,mini=true,clouds=false,focus=null,focusKey=0,marks=[],showMarks=true}=$props();
  let W=$derived(layers?.width||1),H=$derived(layers?.height||1);
  let angle=$derived(((rotation%360)+360)%360);
  let RW=$derived(angle%180?H:W),RH=$derived(angle%180?W:H);
  let transform=$derived('translate('+RW/2+' '+RH/2+') rotate('+angle+') translate('+(-W/2)+' '+(-H/2)+')');
  let zoom=$state(1),cx=$state(0),cy=$state(0),drag=$state(null),newFrame=$state(false),lens=$state(null);
  let vb=$derived([cx-RW/zoom/2,cy-RH/zoom/2,RW/zoom,RH/zoom].join(' '));
  const uid=$props.id();
  const clipId=uid+'-wipe',lensId=uid+'-lens';
  $effect(()=>{layers;angle;fit();drag=null;lens=null;});
  function rotated(x,y){const a=angle*Math.PI/180;return [RW/2+(x-W/2)*Math.cos(a)-(y-H/2)*Math.sin(a),RH/2+(x-W/2)*Math.sin(a)+(y-H/2)*Math.cos(a)]}
  $effect(()=>{focusKey;if(focus){let [x,y,u,v]=focus;zoom=Math.max(1,Math.min(25,.65*Math.min(W/Math.max(1,u-x),H/Math.max(1,v-y))));[cx,cy]=rotated((x+u)/2,(y+v)/2);}});
  $effect(()=>{if(mode!=='Migawka'){newFrame=false;return;}const timer=setInterval(()=>newFrame=!newFrame,Math.max(100,blinkMs));return ()=>clearInterval(timer);});
  function fit(){zoom=1;cx=RW/2;cy=RH/2}
  function point(e,source=false){const node=source?e.currentTarget.querySelector('.sheet-transform'):e.currentTarget;const m=node?.getScreenCTM();if(!m)return [0,0];const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(m.inverse());return [p.x,p.y]}
  function changeZoom(f,p=[cx,cy]){const old=zoom;zoom=Math.max(.15,Math.min(25,zoom*f));cx=p[0]-(p[0]-cx)*old/zoom;cy=p[1]-(p[1]-cy)*old/zoom;}
  function wheel(e){e.preventDefault();changeZoom(e.deltaY<0?1.18:1/1.18,point(e))}
  function setSplit(e){const [x,y]=point(e,true);onSplit?.(Math.round(Math.max(0,Math.min(100,(axis==='horizontal'?y/H:x/W)*100))*10)/10)}
  function down(e){if(![0,1,2].includes(e.button))return;const m=e.currentTarget.getScreenCTM();if(!m)return;if(mode==='Suwak'&&e.button===0&&!e.shiftKey){drag={kind:'split'};setSplit(e)}else{drag={kind:'pan',x:e.clientX,y:e.clientY,cx,cy,s:m.a}}e.currentTarget.setPointerCapture(e.pointerId);e.preventDefault()}
  function move(e){if(drag?.kind==='split'){setSplit(e)}else if(drag){cx=drag.cx-(e.clientX-drag.x)/drag.s;cy=drag.cy-(e.clientY-drag.y)/drag.s}else if(mode==='Lupa'){const [x,y]=point(e,true);lens=[Math.max(0,Math.min(W,x)),Math.max(0,Math.min(H,y))]}}
  function up(){drag=null}
  function key(e){if(mode==='Suwak'&&['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End'].includes(e.key)){e.preventDefault();onSplit?.(e.key==='Home'?0:e.key==='End'?100:Math.max(0,Math.min(100,split+(['ArrowRight','ArrowDown'].includes(e.key)?1:-1)*(e.shiftKey?10:1))));return;}if(e.key==='+'||e.key==='='){e.preventDefault();changeZoom(1.3)}else if(e.key==='-'){e.preventDefault();changeZoom(1/1.3)}else if(e.key==='0')fit();}
  function miniGo(e){const [x,y]=point(e);cx=x;cy=y;if(zoom<=1)zoom=2}
  // Repeated scallops on the four edges, sized in sheet coordinates.
  function cloud(r){let [x,y,u,v]=r;const pad=Math.max(2,Math.min(W,H)/300),step=pad*4;x-=pad;y-=pad;u+=pad;v+=pad;let d='M '+x+' '+y;for(const [ax,ay,bx,by] of [[x,y,u,y],[u,y,u,v],[u,v,x,v],[x,v,x,y]]){const n=Math.max(1,Math.ceil(Math.hypot(bx-ax,by-ay)/step)),dx=(bx-ax)/n,dy=(by-ay)/n;for(let i=1;i<=n;i++){const mx=ax+dx*(i-.5)+dy*.55,my=ay+dy*(i-.5)-dx*.55;d+=' Q '+mx+' '+my+' '+(ax+dx*i)+' '+(ay+dy*i)}}return d+' Z'}
  let radius=$derived(Math.max(2,Math.min(W,H)/7/zoom));
  let panes=$derived(mode==='Obok siebie'?[{label:'A · Stara rewizja',src:layers.a},{label:'B · Nowa rewizja',src:layers.b}]:[{label:mode==='Migawka'?(newFrame?'B · Nowa rewizja':'A · Stara rewizja'):mode,src:mode==='Różnice'?layers.diff:mode==='Kolorowe'?layers.color:mode==='Nowa rewizja'||(mode==='Migawka'&&newFrame)?layers.b:layers.a}]);
</script>
<div class="comparison-view drawing" class:double={mode==='Obok siebie'}>
  {#each panes as p}
    <section class="compare-pane">
      <div class="compare-label">{p.label}{#if mode==='Kolorowe'} · czerwone A / niebieskie B / szare wspólne{/if}</div>
      <svg class:wipe={mode==='Suwak'} class:horizontal={axis==='horizontal'} class:loupe={mode==='Lupa'} viewBox={vb} role={mode==='Suwak'?'slider':'application'} aria-valuemin={mode==='Suwak'?0:undefined} aria-valuemax={mode==='Suwak'?100:undefined} aria-valuenow={mode==='Suwak'?split:undefined} aria-label={mode==='Suwak'?'Granica rewizji na arkuszu':p.label} tabindex="0" onpointerdown={down} onpointermove={move} onpointerup={up} onpointercancel={up} onpointerleave={()=>lens=null} onwheel={wheel} onkeydown={key} oncontextmenu={e=>e.preventDefault()}>
        <g class="sheet-transform" transform={transform}>
          <image href={p.src} x="0" y="0" width={W} height={H}/>
          {#if mode==='Nakładanie'}
            <image href={layers.b} x="0" y="0" width={W} height={H} opacity={blend/100}/>
          {:else if mode==='Suwak'}
            <defs><clipPath id={clipId}><rect x={axis==='horizontal'?0:W*split/100} y={axis==='horizontal'?H*split/100:0} width={axis==='horizontal'?W:W*(1-split/100)} height={axis==='horizontal'?H*(1-split/100):H}/></clipPath></defs>
            <image href={layers.b} x="0" y="0" width={W} height={H} clip-path={'url(#'+clipId+')'}/>
            <line x1={axis==='horizontal'?0:W*split/100} x2={axis==='horizontal'?W:W*split/100} y1={axis==='horizontal'?H*split/100:0} y2={axis==='horizontal'?H*split/100:H} style:stroke="var(--accent)" stroke-width="2.5" vector-effect="non-scaling-stroke"/>
            <g transform={'translate('+(axis==='horizontal'?W/2:W*split/100)+' '+(axis==='horizontal'?H*split/100:H/2)+')'} pointer-events="none"><circle r={Math.max(1,Math.min(W,H)/zoom/45)} style:fill="var(--accent)" stroke="white" vector-effect="non-scaling-stroke"/><text fill="white" text-anchor="middle" dominant-baseline="central" font-size={Math.max(2,Math.min(W,H)/zoom/35)}>{axis==='horizontal'?'↕':'↔'}</text></g>
          {:else if mode==='Lupa'&&lens}
            <defs><clipPath id={lensId}><circle cx={lens[0]} cy={lens[1]} r={radius}/></clipPath></defs>
            <g clip-path={'url(#'+lensId+')'}><circle cx={lens[0]} cy={lens[1]} r={radius} fill="white"/><image href={layers.b} x="0" y="0" width={W} height={H} transform={'translate('+lens[0]+' '+lens[1]+') scale('+loupeFactor+') translate('+(-lens[0])+' '+(-lens[1])+')'}/></g>
            <circle cx={lens[0]} cy={lens[1]} r={radius} fill="none" stroke="#2588f2" stroke-width="2" vector-effect="non-scaling-stroke"/>
          {/if}
          {#if showMarks}
            {#each marks as mark}
              {#if clouds}<path class="revision-cloud" d={cloud(mark.rect)} fill="none" stroke={mark.color} stroke-width="2" vector-effect="non-scaling-stroke"/>
              {:else}<rect x={mark.rect[0]} y={mark.rect[1]} width={mark.rect[2]-mark.rect[0]} height={mark.rect[3]-mark.rect[1]} fill="none" stroke={mark.color} stroke-width="2" stroke-dasharray="6 4" vector-effect="non-scaling-stroke"/>{/if}
            {/each}
          {/if}
        </g>
      </svg>
    </section>
  {/each}
  {#if mini&&layers?.a}<div class="minimap"><svg viewBox={'0 0 '+RW+' '+RH} role="application" aria-label="Minimapa arkusza" tabindex="0" onclick={miniGo} onkeydown={e=>{if(e.key==='Enter'||e.key==='0')fit()}}><g transform={transform}><image href={mode==='Różnice'?layers.diff:layers.a} width={W} height={H}/></g><rect x={cx-RW/zoom/2} y={cy-RH/zoom/2} width={RW/zoom} height={RH/zoom} fill="#2588f21c" stroke="#2588f2" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg></div>{/if}
  <div class="compare-zoom zoom"><button title="Pomniejsz" onclick={()=>changeZoom(1/1.3)}>−</button><button onclick={fit} title="Dopasuj do okna">{Math.round(zoom*100)}%</button><button title="Powiększ" onclick={()=>changeZoom(1.3)}>＋</button></div>
</div>
<style>
  .comparison-view{position:relative;display:grid;grid-template-columns:minmax(0,1fr);flex:1;min-height:0;gap:1px;background:var(--line)}
  .comparison-view.double{grid-template-columns:repeat(2,minmax(0,1fr))}
  .compare-pane{display:flex;min-width:0;min-height:0;flex-direction:column;background:var(--canvas)}
  .compare-label{color:var(--muted);background:var(--surface);padding:8px 12px;border-bottom:1px solid var(--line);font-size:12px}
  .compare-pane svg{display:block;width:100%;height:100%;flex:1;min-height:0;touch-action:none;user-select:none;cursor:grab}
  .compare-pane svg:active{cursor:grabbing}
  svg.wipe{cursor:ew-resize} svg.wipe.horizontal{cursor:ns-resize} svg.loupe{cursor:crosshair}
  .compare-zoom{z-index:2}
  .minimap{position:absolute;bottom:40px;right:12px;width:132px;height:90px;background:#fff;border:1px solid #6b7280;border-radius:4px;box-shadow:0 2px 6px #0005;z-index:2;overflow:hidden}
  .minimap svg{width:100%;height:100%;cursor:crosshair;display:block}
</style>
