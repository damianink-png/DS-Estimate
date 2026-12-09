from pathlib import Path
import json
def replace(path,old,new):
    p=Path(path);s=p.read_text(encoding='utf-8')
    if s.count(old)!=1:raise RuntimeError(f'{path}: expected one occurrence: {old[:120]}')
    p.write_text(s.replace(old,new),encoding='utf-8')

replace('engine.py','    def render(self, index, dpi=160):','    def render(self, index, dpi=160, return_transform=False):')
replace('engine.py','            return cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)', '''            im=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
            if return_transform:
                # The actual renderer mapping, including equal aspect ratio and margins.
                M=ax.transData.get_affine().get_matrix()[:2].copy()
                M[1,:]*=-1;M[1,2]+=im.shape[0]
                return im,M
            return im''')
replace('bridge.py','import impact13 as I13','import impact13 as I13\nimport mixed14 as M14')
replace('bridge.py',"'version':'0.13.0'","'version':'0.14.0'")
replace('test_bridge.py',"['version']=='0.13.0'","['version']=='0.14.0'")
replace('bridge.py',"    elif s['vector']:note='Tryb wektorowy wymaga dwóch PDF albo dwóch CAD; użyto rastra.'","""    elif s['vector'] and {d.kind for d in docs}=={'pdf','cad'}:
        if pairs or any(ignores):note='Mieszane PDF/CAD: odcinki dostępne dla całego arkusza, bez masek i par rzutów. Pozostawiono pełny raster.'
        else:
            try:
                mr,note=M14.mixed_compare(docs,[int(d.get('page',0)) for d in specs],imgs,raster[0],s['dpi'],s['vectorTolerance']);res.append(mr)
            except Exception as e:note='Nie wykonano porównania odcinków PDF/CAD: '+str(e)
    elif s['vector']:note='Wektor wymaga dokumentów zawierających ścieżki; zachowano raster.'""")
replace('session10.py',"'Filtr skanu – '):","'Filtr skanu – ','Odcinki PDF/CAD – '):")
replace('src/App.svelte','<span class="version">0.13 beta</span>','<span class="version">0.14 beta</span>')
for path in ('package.json','src-tauri/tauri.conf.json'):
    p=Path(path);d=json.loads(p.read_text(encoding='utf-8'));d['version']='0.14.0';p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
replace('src-tauri/Cargo.toml','version = "0.13.0"','version = "0.14.0"')
p=Path('README.md');s=p.read_text(encoding='utf-8').replace('0.13 beta','0.14 beta',1)
p.write_text(s+"""
## 0.14 beta
- Dodatkowe porównanie geometryczne prostych odcinków PDF i DXF/DWG. Współrzędne CAD pochodzą z rzeczywistej transformacji renderera i sprawdzonego obrazu. Odcinki dzielone i odwrócone rozpoznawane przez pokrycie przedziałów współliniowych.
- Wynik pomocniczy po wyrównaniu rastrowym: tolerancja w mm na papierze PDF, nie w jednostkach detalu. Nie analizuje tekstów, krzywych, wypełnień, stylów ani wielokrotnych kopii odcinka. Działa na całym arkuszu bez par i masek; nie zastępuje niezależnego wyniku rastrowego. Niskie pokrycie wymaga weryfikacji.
- Pełnorozdzielczościowe doprecyzowanie przesunięcia całkowitopikselowego: 25 kandydatów, pełna różnica szarości z uwzględnieniem obszarów poza wspólnym polem. Nie zwiększa tolerancji ani nie zmienia skali/obrotu.
""",encoding='utf-8')
