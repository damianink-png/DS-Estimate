from pathlib import Path
import base64,io,json
import numpy as np
from PIL import Image
import cv2,pytest
import engine as E
import session10 as S
from bridge import process
from test_engine import drawing
from test_bridge import specs

def read_png(s):
    return np.array(Image.open(io.BytesIO(base64.b64decode(s.split(',',1)[1]))))

def test_exact_proof_does_not_hide_changes():
    a=drawing();b=E.warp(a,E.shift(37,44),a.shape)
    M,q,method=S.exact_translation(a,b)
    assert np.array_equal(M,E.shift(-37,-44)) and q==1
    b[200,210]=128
    assert S.exact_translation(a,b) is None
    r=E.compare(a,b,local=True,tolerance=0,min_pixels=1)
    assert r.added+r.removed>0

def test_fast_threshold_equivalence():
    rng=np.random.default_rng(1337)
    a=(rng.random((80,100))>.1).astype(np.uint8)*255
    b=(rng.random((80,100))>.1).astype(np.uint8)*255
    ia,ib=E.ink(a),E.ink(b)
    for tol in (0,1,2):
        add=(ib>0)&(cv2.distanceTransform(1-ia,cv2.DIST_L2,5)>tol)
        rem=(ia>0)&(cv2.distanceTransform(1-ib,cv2.DIST_L2,5)>tol)
        r=E.compare(a,b,auto=False,tolerance=tol,min_pixels=1)
        assert r.added==add.sum() and r.removed==rem.sum()

def test_cache_change_same_dimensions(tmp_path):
    p=tmp_path/'a.png';a=drawing();Image.fromarray(a).save(p);spec={'path':str(p)}
    d,b=S.cached_render(spec,160,tmp_path)
    assert np.array_equal(a,b)
    a[35:60,35:60]=0;Image.fromarray(a).save(p)
    d,b=S.cached_render(spec,160,tmp_path)
    assert np.array_equal(a,b) and len(list((tmp_path/'render-cache').glob('*.png')))==2

def test_aligned_layers_and_changed_source(tmp_path):
    a=drawing();b=E.warp(a,E.shift(37,44),a.shape)
    p,q=tmp_path/'a.png',tmp_path/'b.png'
    Image.fromarray(a).save(p);Image.fromarray(b).save(q)
    req={'op':'compare','docs':[{'path':str(x)} for x in (p,q)],'settings':{'dpi':100}}
    d=process(req,tmp_path);assert d['results'][0]['layer']
    z=process({'op':'result_layers','index':0},tmp_path)
    assert np.array_equal(read_png(z['a']),read_png(z['b']))
    b[10:30,10:30]=0;Image.fromarray(b).save(q)
    with pytest.raises(ValueError):process({'op':'result_layers','index':0},tmp_path)

def test_layers_for_local_pair(tmp_path):
    s=specs('auto_rzuty_A.png','auto_rzuty_B.png');d=process({'op':'detect',**s},tmp_path)
    s['pairs']=[[p[0],p[1]] for p in d['proposals']]
    d=process({'op':'compare',**s},tmp_path)
    for i,r in enumerate(d['results']):
        z=process({'op':'result_layers','index':i},tmp_path)
        assert read_png(z['a']).shape==read_png(z['b']).shape==(r['height'],r['width'])

def test_pdf_vector_layers(tmp_path):
    s=specs('wektor_A.pdf','wektor_B.pdf');d=process({'op':'compare',**s},tmp_path)
    i=next(i for i,r in enumerate(d['results']) if r['unit']=='obiekty')
    z=process({'op':'result_layers','index':i},tmp_path)
    assert z['width']==d['results'][i]['width']

def test_session_roundtrip_and_file_change(tmp_path):
    p,q=tmp_path/'a.png',tmp_path/'b.png'
    for f in (p,q):Image.fromarray(drawing()).save(f)
    spec={'docs':[{'path':str(x)} for x in (p,q)],'settings':{'dpi':100},'pairs':[],'ignores':[[],[]]}
    d=process({'op':'save_session','folder':str(tmp_path),'spec':spec},tmp_path)
    assert process({'op':'load_session','path':d['path']},tmp_path)['spec']==spec
    p.write_bytes(b'changed')
    with pytest.raises(ValueError):process({'op':'load_session','path':d['path']},tmp_path)

def test_page_proposal_reorder(tmp_path):
    import pymupdf as p
    paths=[tmp_path/'a.pdf',tmp_path/'b.pdf']
    for path,labels in zip(paths,[('PART-A','PART-B'),('PART-B','PART-A')]):
        with p.open() as doc:
            for i,label in enumerate(labels):
                pg=doc.new_page(width=200,height=100);pg.insert_text((20,50),label,fontsize=18)
            doc.save(path)
    d=process({'op':'match_pages','paths':[str(x) for x in paths]},tmp_path)
    assert [(p['a'],p['b']) for p in d['pairs']]==[(0,1),(1,0)],d

def test_title_metadata(tmp_path):
    import pymupdf as p
    paths=[tmp_path/'a.pdf',tmp_path/'b.pdf']
    for path,mat in zip(paths,['S355J2','S690QL']):
        with p.open() as d:
            pg=d.new_page(width=200,height=200);pg.insert_text((20,30),'MATERIAL: '+mat);pg.draw_rect(p.Rect(20,50,130,100));d.save(path)
    d=process({'op':'compare','docs':[{'path':str(x)} for x in paths]},tmp_path)
    assert {'field':'Materiał','old':'S355J2','new':'S690QL'} in d['annotations']


def test_legacy_cad_layout_order(tmp_path,monkeypatch):
    class OldCad:
        def layout_names(self):return ['Layout1','Layout2','Model']
        def layout(self,name):return [1,2] if name=='Model' else []
    monkeypatch.setattr(E,'read_cad',lambda p:OldCad())
    assert E.open_document(tmp_path/'legacy.dxf').pages==['Model','Layout1','Layout2']


def test_manual_view_preview_and_saved_comparison(tmp_path):
    a = np.full((120, 180), 255, np.uint8)
    b = a.copy()
    shape = np.full((32, 52), 255, np.uint8)
    cv2.line(shape, (5, 6), (40, 23), 0, 2)
    cv2.circle(shape, (38, 9), 4, 0, 2)
    a[15:47, 20:72] = shape
    b[40:92, 110:142] = np.rot90(shape)
    paths = [tmp_path / 'a.png', tmp_path / 'b.png']
    for path, image in zip(paths, (a, b)):
        Image.fromarray(image).save(path)
    spec = dict(
        docs=[{'path': str(path)} for path in paths],
        pairs=[[[15, 11, 76, 52], [106, 36, 147, 96]]],
        viewPoints=[[[[25, 21], [60, 38]], [[116, 86], [133, 51]]]],
        settings={'vector': False, 'tolerance': 0},
    )
    saved = process({'op': 'save_session', 'folder': str(tmp_path), 'spec': spec}, tmp_path)
    restored = process({'op': 'load_session', 'path': saved['path']}, tmp_path)['spec']
    assert restored == spec
    data = process({'op': 'compare', **restored}, tmp_path)
    result = data['results'][1]
    assert result['method'] == 'wyrównanie ręczne'
    assert result['added'] == result['removed'] == 0
    assert data['meta']['viewPoints'] == spec['viewPoints']
    preview = process({'op': 'preview_view', 'index': 0, **restored}, tmp_path)
    layers = process({'op': 'result_layers', 'index': 1}, tmp_path)
    assert preview['a'] == layers['a'] and preview['b'] == layers['b']
    bad = {**spec, 'viewPoints': [[[[0, 0], [60, 38]], [[116, 86], [133, 51]]]]}
    with pytest.raises(ValueError, match='Rzut 1:.*wewnątrz'):
        process({'op': 'compare', **bad}, tmp_path)


def test_six_aligned_views_in_one_overlay(tmp_path):
    a = np.full((150, 450), 255, np.uint8)
    b = a.copy()
    pairs = []
    points = []
    for i in range(6):
        x = i * 70
        a[25:37, x+12:x+33] = 0
        b[66:78, x+25:x+46] = 0
        pairs.append([[x, 12, x+55, 55], [x+4, 55, x+65, 99]])
        points.append([[[x+12, 25], [x+32, 36]], [[x+25, 66], [x+45, 77]]])
    paths = [tmp_path / 'a.png', tmp_path / 'b.png']
    for path, image in zip(paths, (a, b)):
        Image.fromarray(image).save(path)
    process({
        'op': 'compare', 'docs': [{'path': str(path)} for path in paths],
        'pairs': pairs, 'viewPoints': points, 'settings': {'vector': False},
    }, tmp_path)
    sheet = process({'op': 'view_sheet'}, tmp_path)
    old, new = read_png(sheet['a']), read_png(sheet['b'])
    assert old.shape == (1080, 2280)
    assert np.array_equal(old, new)
    for y in (0, 540):
        for x in (0, 760, 1520):
            assert (old[y+34:y+540, x:x+760] == 0).any()


def test_page_proposal_number_in_title_block_survives_revision_changes(tmp_path):
    import pymupdf
    paths = [tmp_path/'a.pdf', tmp_path/'b.pdf']
    for path, order, revision in zip(paths, [(1,2),(2,1)], ['Review','Production']):
        with pymupdf.open() as doc:
            for n in order:
                page=doc.new_page(width=400,height=300)
                page.insert_text((30,70),f'{revision} text {n}')
                page.insert_text((200,250),f'Sheet: {n}/2')
                page.insert_text((200,270),'ABC-20_PRO.dwg')
            doc.save(path)
    matches = S.page_proposals(paths,tmp_path)['pairs']
    assert [(p['a'],p['b']) for p in matches]==[(0,1),(1,0)]
    assert all('tabliczce' in p['basis'] for p in matches)


def test_document_page_comparison_leaves_current_result_intact(tmp_path):
    import pymupdf
    paths = [tmp_path/'a.pdf', tmp_path/'b.pdf']
    for path, end in zip(paths, (80, 110)):
        with pymupdf.open() as pdf:
            pdf.new_page(width=200,height=100)
            page=pdf.new_page(width=200,height=100)
            page.draw_line((20,30),(end,30))
            pdf.save(path)
    docs = [{'path':str(path),'page':0} for path in paths]
    process({'op':'compare','docs':docs,'settings':{'vector':False}},tmp_path)
    before = (tmp_path/'manifest.json').read_bytes()
    for doc in docs:
        doc['page']=1
    result = process({'op':'compare_page','docs':docs,'settings':{'dpi':160}},tmp_path)
    assert result['dpi']==110 and result['src'].startswith('data:image/png;base64,')
    assert result['results'][0]['added'] or result['results'][0]['removed']
    assert (tmp_path/'manifest.json').read_bytes()==before
