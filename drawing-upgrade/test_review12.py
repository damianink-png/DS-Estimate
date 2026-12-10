from pathlib import Path
import numpy as np
from PIL import Image
import pymupdf
import cv2
import review12 as R
from bridge import process

def test_colored_masks():
    a=np.full((50,50),255,np.uint8);b=a.copy()
    a[5,5]=0;b[10,10]=0;a[20,20]=b[20,20]=0
    z=R.colored(a,b)
    assert tuple(z[5,5])==(225,70,42)
    assert tuple(z[10,10])==(25,90,220)
    assert tuple(z[20,20])==(105,105,105)
    assert tuple(z[0,0])==(255,255,255)

def test_technical_hints():
    c=R.technical_hint({'old':'Ø50 H7','new':'Ø55 H7'})
    assert c['delta']==5 and c['advisory']
    assert R.technical_hint({'old':'Ra 3,2','new':'Ra 6,3'})['delta']>3
    assert R.technical_hint({'old':'a4','new':'z6'}) is None
    assert R.technical_hint({'old':'PART 50','new':'PART 55'}) is None

def test_full_review_report(tmp_path):
    a=np.full((150,200),255,np.uint8);cv2.rectangle(a,(20,20),(180,130),0,2);b=a.copy();cv2.circle(b,(90,65),16,0,2)
    p,q=tmp_path/'a.png',tmp_path/'b.png'
    for path,im in ((p,a),(q,b)):Image.fromarray(im).save(path)
    cache=tmp_path/'cache'
    d=process({'op':'compare','docs':[{'path':str(x)} for x in (p,q)],'settings':{'auto':False,'dpi':100}},cache)
    assert d['results'][0]['changes']
    z=process({'op':'result_layers','index':0},cache)
    assert z['color'].startswith('data:image/png;base64,')
    out=Path(process({'op':'export','folder':str(tmp_path),'reviewed':{'0:0':True},'comments':{'0:0':'Sprawdzono średnicę'}},cache)['path'])
    assert 'Sprawdzono średnicę' in (out/'weryfikacja.csv').read_text(encoding='utf-8-sig')
    with pymupdf.open(out/'raport_zmian.pdf') as pdf:
        assert len(pdf)==len(d['results'])
        ann=list(pdf[0].annots())
        assert ann and 'Sprawdzono średnicę' in ann[0].info['content']


def test_circle_diameter_geometry(tmp_path):
    import ezdxf
    from types import SimpleNamespace
    docs=[]
    for i,diam in enumerate((50,55)):
        d=ezdxf.new(units=4);d.modelspace().add_circle((20,30),diam/2);d.modelspace().add_circle((20,30),5)
        p=tmp_path/f'{i}.dxf';d.saveas(p);docs.append(SimpleNamespace(path=p,pages=['Model']))
    rows,note=R.circle_changes(docs,[0,0],.1)
    assert len(rows)==1 and rows[0]['old']=='Ø50 mm' and rows[0]['new'].startswith('Ø55 mm'),rows


def test_revision_pdf_exports_two_marked_fragments(tmp_path):
    import pymupdf
    from bridge import process

    source = tmp_path/'source.pdf'
    with pymupdf.open() as pdf:
        page=pdf.new_page(width=200,height=100)
        page.insert_text((50,50),'2484')
        pdf.save(source)
    entry={'docs':[{'path':str(source),'page':0}]*2,'rects':[[48,38,78,52],None],
           'description':'Możliwy wymiar · 2484 → 2500'}
    r=process({'op':'revision_pdf','folder':str(tmp_path),'entries':[entry]},tmp_path)
    with pymupdf.open(r['path']) as report:
        assert len(report)==1 and len(report[0].get_images())==2
        assert 'Możliwy wymiar' in report[0].get_text()
