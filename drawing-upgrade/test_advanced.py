import json, shutil
import numpy as np
import cv2
import pytest
import ezdxf
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import engine as E
import vector_engine as V
import advanced as A
import views
from bridge import process

def test_manual_three_points():
    b=np.array([[10.,10.],[100.,15.],[15.,70.]])
    a=b@np.array([[0.,1.],[-1.,0.]])+[200.,30.]
    M=A.manual_transform(a,b)
    assert np.max(np.abs(b@M[:,:2].T+M[:,2]-a))<1e-8
    with pytest.raises(ValueError):A.manual_transform(a*1.25,b)
    M=A.manual_transform(a*1.25,b,True)
    assert abs(np.linalg.norm(M[:,0])-1.25)<1e-8
    with pytest.raises(ValueError):A.manual_transform([[0,0],[1,1],[2,2]],b)
    with pytest.raises(ValueError):A.manual_transform(a*np.array([-1,1]),b)

def test_manual_two_points_with_rotation_and_scaling():
    b = np.array([[10., 10.], [100., 15.]])
    a = 1.25 * (b @ np.array([[0., 1.], [-1., 0.]])) + [200., 30.]
    transform = A.manual_transform(a, b, allow_scale=True)
    np.testing.assert_allclose(b @ transform[:, :2].T + transform[:, 2], a)
    with pytest.raises(ValueError, match='skali'):
        A.manual_transform(a, b)
    with pytest.raises(ValueError, match='6 px'):
        A.manual_transform(a, [b[0], b[0]])


def test_manual_two_points_compare_and_restore(tmp_path):
    a = asymmetric()
    b = np.rot90(a).copy()
    paths = [tmp_path / 'a.png', tmp_path / 'b.png']
    for path, drawing in zip(paths, (a, b)):
        Image.fromarray(drawing).save(path)
    anchors_a = [[30, 30], [140, 110]]
    anchors_b = [[y, a.shape[1] - 1 - x] for x, y in anchors_a]
    spec = dict(docs=[{'path': str(path)} for path in paths],
                anchors=[anchors_a, anchors_b],
                settings=dict(auto=False, vector=False, tolerance=0))
    session = process(dict(op='save_session', folder=str(tmp_path), spec=spec), tmp_path)
    restored = process(dict(op='load_session', path=session['path']), tmp_path)['spec']
    assert restored['anchors'] == spec['anchors']
    result = process(dict(op='compare', **restored), tmp_path)['results'][0]
    assert result['method'] == 'wyrównanie ręczne'
    assert result['added'] == result['removed'] == 0


def asymmetric():
    m=np.full((150,220),255,np.uint8)
    cv2.rectangle(m,(12,10),(205,132),0,2);cv2.circle(m,(60,35),14,0,2)
    cv2.circle(m,(160,98),23,0,2);cv2.line(m,(30,100),(115,70),0,2)
    return m

def test_quarter_turn():
    a=asymmetric();b=np.rot90(a).copy()
    M,q,_=E.align(a,b,local=True)
    assert q>.9 and abs(np.linalg.norm(M[:,0])-1)<1e-6
    r=E.compare(a,b,local=True,tolerance=2)
    assert r.added+r.removed<50

def test_rotated_pair_proposals():
    a=np.full((600,800),255,np.uint8);b=a.copy();r=asymmetric();s=np.rot90(r).copy()
    a[60:210,70:290]=r;b[300:520,500:650]=s
    pairs,na,nb=views.propose(a,b)
    assert len(pairs)==1 and pairs[0][2]>.85,(pairs,na,nb)

def makecad(path,rad=12.,text='50 H7',unit=4,factor=1.):
    d=ezdxf.new(units=unit);m=d.modelspace()
    m.add_line((0,0),(100*factor,0));m.add_line((0,0),(0,70*factor))
    m.add_circle((50*factor,35*factor),rad*factor)
    m.add_text(text,dxfattribs={'insert':(15*factor,80*factor),'height':4*factor})
    d.saveas(path)

def test_cad_identical_and_diameter(tmp_path):
    p,q=tmp_path/'a.dxf',tmp_path/'b.dxf';makecad(p);makecad(q)
    d=[E.open_document(p),E.open_document(q)]
    r,n=A.cad_compare(d,[0,0],.05);assert r.added==r.removed==0
    makecad(q,rad=13,text='55 H8')
    r,n=A.cad_compare(d,[0,0],.05)
    assert r.added>0 and r.removed>0
    assert any(c['old']=='50 H7' and c['new']=='55 H8' for c in r.changes),r.changes

def test_cad_units(tmp_path):
    p,q=tmp_path/'a.dxf',tmp_path/'b.dxf';makecad(p);makecad(q,unit=5,factor=.1)
    r,n=A.cad_compare([E.open_document(p),E.open_document(q)],[0,0],.05)
    assert r.added==r.removed==0,(r.changes,n)

def test_cad_bridge(tmp_path):
    p,q=tmp_path/'a.dxf',tmp_path/'b.dxf';makecad(p);makecad(q,rad=14)
    d=process({'op':'compare','docs':[{'path':str(x)} for x in (p,q)],'settings':{'dpi':100}},tmp_path/'cache')
    assert any(r['name']=='Wektor – CAD' and r['added']>0 for r in d['results']),d['note']

def test_technical_categories():
    assert 'materiał' in A.category('S355J2','S690QL')
    assert 'chropowatość' in A.category('Ra 12.5','Ra 3.2')
    assert 'spoin' in A.category('a4','a6')
    assert 'tolerancja' in A.category('50 H7','55 H8')

def test_unique_moved_not_hidden():
    def item(x):return dict(kind='l',pts=np.array([[x,10.],[x+20,30.]]),w=1.,text='',style=None)
    base=np.full((150,150,3),255,np.uint8)
    r=V.compare_items([item(10)],[item(80)],base,.1,'Wektor')
    assert r.added==r.removed==1
    assert 'przesunięcie' in r.changes[0]['type']
    r=V.compare_items([item(10),item(40)],[item(80)],base,.1,'Wektor')
    assert not any('przesunięcie' in c['type'] for c in r.changes)

def test_ocr_offline():
    try:exe=A.tesseract()
    except RuntimeError:pytest.skip('Tesseract not installed')
    from matplotlib import font_manager
    im=Image.new('L',(900,220),255);draw=ImageDraw.Draw(im);font=ImageFont.truetype(font_manager.findfont('DejaVu Sans'),46)
    draw.text((40,60),'MATERIAL S355J2',font=font,fill=0)
    items,low=A.ocr_items(np.array(im),'eng')
    assert 'S355' in ' '.join(x['text'] for x in items).upper()
    # Verify the full language selection can initialize, not just English.
    items,low=A.ocr_items(np.array(im),'pol+eng+deu+fra')
    assert items

def test_batch_and_exports(tmp_path):
    a=tmp_path/'A';b=tmp_path/'B';dest=tmp_path/'reports';cache=tmp_path/'cache'
    for p in (a,b,dest,cache):p.mkdir()
    im=asymmetric();Image.fromarray(im).save(a/'1000_revA.png');shutil.copyfile(a/'1000_revA.png',b/'1000_revB.png')
    Image.fromarray(im).save(a/'2000_revA.png');mod=im.copy();cv2.circle(mod,(90,100),10,0,2);Image.fromarray(mod).save(b/'2000_revB.png')
    for folder,name in ((a,'3000_revA.png'),(a,'3000_revB.png'),(b,'3000_revC.png'),(b,'4000_revA.png'),(a,'5000_revA.png')):
        Image.fromarray(im).save(folder/name)
    d=process({'op':'batch','folders':[str(a),str(b)],'folder':str(dest),'settings':{'dpi':100}},cache)
    rows={r['key']:r['status'] for r in d['rows']}
    assert rows['plik:1000']=='Identyczny plik' and rows['plik:2000']=='Wykryto różnice'
    assert 'niejednoznaczna' in rows['plik:3000'] and rows['plik:4000']=='Nowy' and rows['plik:5000']=='Usunięty'
    assert all((Path(d['path'])/f).exists() for f in ('raport.html','raport.pdf','zestawienie.xlsx','zestawienie.csv'))
    from openpyxl import load_workbook
    assert load_workbook(Path(d['path'])/'zestawienie.xlsx').active.max_row==6

def test_pdf_drawing_number(tmp_path):
    import pymupdf as p
    f=tmp_path/'random.pdf'
    doc=p.open();page=doc.new_page();page.insert_text((50,80),'DRAWING NO: AB-1234');doc.save(f);doc.close()
    assert A.drawing_key(f)=='nr:ab-1234'

def test_no_formula_in_report():
    assert A.safe_cell('=SUM(1,2)').startswith("'")
    assert A.safe_cell('ABC-123')=='ABC-123'


def test_bundled_dwg_roundtrip(tmp_path):
    import subprocess
    root=Path(__file__).parent/'tools'/'libredwg'
    exes=list(root.rglob('dxf2dwg.exe')) if root.is_dir() else []
    if not exes:pytest.skip('Bundled LibreDWG unavailable')
    paths=[]
    for i,rad in enumerate((12.,14.)):
        dxf=tmp_path/f'sample_{i}.dxf';dwg=dxf.with_suffix('.dwg')
        makecad(dxf,rad=rad)
        cmd=[str(exes[0]),'--as','r2000','-o',str(dwg),str(dxf)]
        p=subprocess.run(cmd,capture_output=True,timeout=60)
        assert dwg.is_file() and p.returncode==0,(p.returncode,p.stderr[-1000:])
        paths.append(dwg)
    docs=[E.open_document(p) for p in paths]
    r,n=A.cad_compare(docs,[0,0],.05)
    assert r.added>0 and r.removed>0,(r.changes,n)


def test_cad_reports_circle_diameter_and_missing_xref(tmp_path):
    paths = [tmp_path/'a.dxf',tmp_path/'b.dxf']
    for path,radius in zip(paths,(6,7)):
        drawing=ezdxf.new(units=4)
        drawing.layers.new('OTWORY')
        drawing.modelspace().add_circle((20,30),radius,dxfattribs={'layer':'OTWORY'})
        drawing.add_xref_def('missing.dwg','PODKLAD')
        drawing.saveas(path)
    docs=[E.open_document(path) for path in paths]
    result,note=A.cad_compare(docs,[0,0],.05)
    assert len(result.changes)==1
    change=result.changes[0]
    assert (change['type'],change['old'],change['new'])==('Zmieniono średnicę okręgu','Ø12 mm','Ø14 mm')
    assert all(side['layer']=='OTWORY' and side['type']=='CIRCLE' for side in change['cad'])
    assert 'missing.dwg' in note and 'Brak pliku względem rysunku' in note
