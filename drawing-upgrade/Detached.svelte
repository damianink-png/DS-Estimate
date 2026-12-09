<script>
  import {onMount} from 'svelte';
  import {invoke} from '@tauri-apps/api/core';
  import CompareModes from './CompareModes.svelte';
  let snapshot=$state(null),error=$state(''),rotation=$state(0);
  onMount(()=>{invoke('detached_data').then(d=>snapshot=d).catch(e=>error=String(e))});
</script>
<div class="app">
  <header><div class="brand"><div><strong>DS Drawing Compare · rewizja B</strong><small>Osobne okno – migawka wyniku z chwili otwarcia. Przenieś na drugi monitor.</small></div></div><button onclick={()=>rotation=(rotation+90)%360}>↻ Obróć</button></header>
  {#if snapshot}<main class="workspace" style="grid-template-columns:1fr;padding:10px"><article class="panel drawing-card"><CompareModes layers={snapshot} mode="Nowa rewizja" {rotation} mini={true}/></article></main>{:else}<p>{error||'Wczytywanie podglądu…'}</p>{/if}
  <footer>Osobny widok nie zmienia wyniku analizy ani ustawień głównego okna.</footer>
</div>
