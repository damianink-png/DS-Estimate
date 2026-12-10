import numpy as np
import cv2, pytest
import engine as E
import vector_engine as V
import refine as R
import advanced as A
from bridge import process
from pathlib import Path
import ezdxf

def line(a,b,w=1.):
    return dict(kind='l',pts=np.asarray([a,b],float),w=w,text='',style=None)

def test_hatch_periodicity_and_thick_contour():
    u=np.array([1.,1.])/np.sqrt(2);v=np.array([-1.,1.])/np.sqrt(2)
    items=[line(v*i*5+u*50,v*i*5+u*100) for i in range(8)]
    items+=[line([0,0],[100,100],4),line([10,10],[100,10]),line([10,10],[10,100])]
    assert R.hatch_candidates(items,10)==set(range(8))
    kept,h,t,n=R.filter_items(items,10,0,True)
    assert (h,t,n)==(8,0,8) and len(kept)==3
    assert R.hatch_candidates(items[:4],10)==set()

def test_thin_filter_preserves_text_and_fills():
    items=[line([0,0],[30,30],1),line([0,5],[30,5],3),dict(kind='t',pts=np.array([[0,0],[5,5]]),w=.5,text='H7',style=None),dict(kind='f',pts=np.array([[0,0],[5,5],[6,0]]),w=0,text='',style=None)]
    kept,h,t,n=R.filter_items(items,10,.15,False)
    assert (h,t,n)==(0,1,1) and [x['kind'] for x in kept]==['l','t','f']

def make_pdf(path,extra=False):
    import pymupdf as p
    with p.open() as doc:
        page=doc.new_page(width=400,height=300)
        page.draw_rect(p.Rect(30,40,360,260),width=1.4,color=(0,0,0))
        page.insert_text((90,210),'50 H7',fontsize=12)
        for i in range(8):
            page.draw_line((50+5*i,80),(100+5*i,130),width=.4,color=(0,0,0))
        if extra:page.draw_line((150,40),(150,100),width=.35,color=(0,0,0))
        doc.save(path)

def test_filtered_pdf_keeps_full_result(tmp_path):
    a,b=tmp_path/'a.pdf',tmp_path/'b.pdf';make_pdf(a);make_pdf(b,True)
    d=process({'op':'compare','docs':[{'path':str(x)} for x in (a,b)],'settings':{'auto':False,'dpi':160,'thinMm':.18,'hatch':True}},tmp_path/'cache')
    full=[r for r in d['results'] if r['name'].startswith('Wektor')]
    filtered=[r for r in d['results'] if r['name'].startswith('Filtry PDF')]
    assert len(full)==len(filtered)==1,d['note']
    assert full[0]['added']>=1 and filtered[0]['added']==0,(full,filtered)
    assert 'Pełny wynik zachowano' in d['note']

def test_technical_categories():
    for a,b,w in [('42CrMo4','C45','materiał'),('Ra 3,2','Ra 6,3','chropowatość'),('a 5','a 6','spoin'),('⟂ 0,1 A','⟂ 0,2 A','geometryczna'),('50 %%p0.2','50 %%p0.1','tolerancja'),('%%c50','%%c55','wymiar'),('50 h6','50 h7','pasowanie')]:
        assert w in R.category(a,b),(a,b,R.category(a,b))

def test_native_dimension_measurement():
    d=ezdxf.new(units=4);m=d.modelspace()
    obj=m.add_linear_dim(base=(0,20),p1=(0,0),p2=(50,0),angle=0)
    obj.render()
    items=R.dimension_items(d,m,1.)
    assert len(items)==1 and '50' in items[0]['text'] and 'Wymiar CAD' in items[0]['text'],items

def test_rotate_search_no_scale():
    a=np.full((90,140),255,np.uint8)
    cv2.rectangle(a,(8,8),(120,72),0,2);cv2.circle(a,(30,30),12,0,2);cv2.line(a,(48,54),(98,20),0,2)
    b=np.full((300,400),255,np.uint8);b[110:250,180:270]=np.rot90(a)
    r,q,second=E.auto_find(a,b,False)
    assert q>.95 and max(abs(x-y) for x,y in zip(r,(180,110,270,250)))<=2,(r,q,second)

def test_ecc_scale_and_clipping_safety():
    a=np.full((240,300),255,np.uint8)
    cv2.rectangle(a,(50,45),(245,180),0,2);cv2.circle(a,(95,95),25,0,2);cv2.line(a,(80,155),(180,70),0,2)
    b=E.warp(a,E.shift(4,-3),a.shape)
    M,q,method=E.align(a,b,True,False)
    assert q>.95 and abs(np.linalg.norm(M[:,0])-1.)<1e-6
    assert abs(np.linalg.det(M[:,:2])-1)<1e-5
    assert np.max(np.abs(M[:,2]-[-4,3]))<3

def test_report_filter_keeps_metadata(tmp_path):
    a,b=tmp_path/'a.pdf',tmp_path/'b.pdf';make_pdf(a);make_pdf(b,True)
    cache=tmp_path/'cache'
    process({'op':'compare','docs':[{'path':str(x)} for x in (a,b)],'settings':{'auto':False,'dpi':100,'thinMm':.18}},cache)
    d=process({'op':'export','folder':str(tmp_path)},cache)
    assert 'thinMm' in (Path(d['path'])/'ustawienia.json').read_text(encoding='utf-8')
    assert 'Filtry PDF' in (Path(d['path'])/'raport.html').read_text(encoding='utf-8')

def test_invalid_filter(tmp_path):
    with pytest.raises(ValueError):process({'op':'load','settings':{'thinMm':1.}},tmp_path/'cache')


def test_near_exact_translation_keeps_real_addition():
    a=np.full((420,620),255,np.uint8)
    cv2.rectangle(a,(70,70),(430,300),0,3)
    cv2.line(a,(85,280),(250,160),0,3)
    cv2.circle(a,(140,130),27,0,3)
    b=a.copy()
    cv2.circle(b,(265,115),10,0,2)
    moved=E.warp(b,E.shift(17,-12),b.shape)
    fit=R.near_exact_translation(a,moved)
    assert fit is not None
    assert np.array_equal(fit[0],E.shift(-17,12))
    result=E.compare(a,moved,tolerance=1,min_pixels=1)
    assert result.added>0 and result.removed==0
    assert R.near_exact_translation(a,np.rot90(b)) is None
