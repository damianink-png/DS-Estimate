from pathlib import Path
import cv2,numpy as np,pytest
from PIL import Image
import engine as E
import series15 as S
import mixed14 as M
from bridge import process

@pytest.mark.parametrize('tol',[2,3,7,12])
def test_tiled_exact(tol):
    rng=np.random.default_rng(42)
    a=np.zeros((321,457),np.uint8);b=a.copy()
    a[30:130,60:170]=(rng.random((100,110))<.1)
    b[25:140,55:160]=(rng.random((115,105))<.1)
    a[197,253]=1;b[202,257]=1
    aa=(b>0)&(cv2.distanceTransform(1-a,cv2.DIST_L2,5)>tol)
    rr=(a>0)&(cv2.distanceTransform(1-b,cv2.DIST_L2,5)>tol)
    x,y=S.tiled_differences(a,b,tol,64)
    assert np.array_equal(x,aa) and np.array_equal(y,rr)

def test_near_two_equivalence():
    a=np.zeros((100,100),np.uint8);a[20,30]=a[2,0]=a[98,99]=1
    assert np.array_equal(S.near_two(a),cv2.distanceTransform(1-a,cv2.DIST_L2,3)<=2)
    a[:]=0
    assert not S.near_two(a).any()

def test_large_a0_tile_equivalence():
    a=np.zeros((3400,4800),np.uint8);b=a.copy()
    for x in range(100,4700,200):
        cv2.line(a,(x,10),(x,3350),1,1);cv2.line(b,(x+3,10),(x+3,3350),1,1)
    cv2.circle(b,(2048,1024),45,1,1)
    x,y=S.tiled_differences(a,b,3)
    assert np.array_equal(x,(b>0)&(cv2.distanceTransform(1-a,cv2.DIST_L2,5)>3))
    assert np.array_equal(y,(a>0)&(cv2.distanceTransform(1-b,cv2.DIST_L2,5)>3))

def test_bezier_and_curve_coverage():
    radius=100.;k=0.5522847498307936
    points=S.bezier_points(np.array([radius,0]),np.array([radius,k*radius]),np.array([k*radius,radius]),np.array([0,radius]))
    angles=np.linspace(0,np.pi/2,120)
    exact=np.column_stack((radius*np.cos(angles),radius*np.sin(angles)))
    a=[np.array([p,q])+110 for p,q in zip(points,points[1:])]
    b=[np.array([p,q])+110 for p,q in zip(exact,exact[1:])]
    r,c=M.compare_segments(a,b,np.full((250,250,3),255,np.uint8),.2,True)
    assert c>.99 and r.added==r.removed==0,(r.added,r.removed,c)
    b=[s+np.array([3,3]) for s in b]
    r,c=M.compare_segments(a,b,np.full((250,250,3),255,np.uint8),.2,True)
    assert r.added>0 and r.removed>0 and c<.9

def test_pdf_cad_circle_end_to_end(tmp_path):
    import ezdxf,pymupdf
    d=ezdxf.new(units=4);m=d.modelspace();m.add_circle((50,50),30);m.add_line((0,0),(100,0));m.add_line((0,0),(0,100))
    cad=tmp_path/'a.dxf';d.saveas(cad);im,T=E.open_document(cad).render(0,100,return_transform=True);H,W=im.shape
    pdf=tmp_path/'b.pdf'
    def make(radius):
        with pymupdf.open() as p:
            page=p.new_page(width=W*72/100,height=H*72/100)
            xy=lambda q:tuple((T[:,:2]@np.asarray(q)+T[:,2])*72/100)
            page.draw_line(xy((0,0)),xy((100,0)),width=.4);page.draw_line(xy((0,0)),xy((0,100)),width=.4)
            page.draw_circle(xy((50,50)),float(abs(T[0,0])*radius*72/100),width=.4);p.save(pdf)
    make(30)
    spec={'op':'compare','docs':[{'path':str(x)} for x in (cad,pdf)],'settings':{'auto':False,'dpi':100,'vectorTolerance':.2}}
    result=process(spec,tmp_path/'cache');r=next((x for x in result['results'] if x['name'].startswith('Ścieżki PDF/CAD')),None)
    assert r is not None,result['note']
    assert r['added']==r['removed']==0,r
    pdf.unlink();make(32)
    result=process(spec,tmp_path/'cache');r=next(x for x in result['results'] if x['name'].startswith('Ścieżki PDF/CAD'))
    assert r['added']>0 and r['removed']>0

def test_skew_and_cleanup():
    a=np.full((640,800),255,np.uint8)
    for y in (70,180,350,520):cv2.line(a,(70,y),(730,y),0,2)
    for x in (100,280,500,680):cv2.line(a,(x,60),(x,580),0,2)
    b=E.warp(a,cv2.getRotationMatrix2D((400,320),2.2,1.),a.shape)
    aa,bb=S.skew_angle(a),S.skew_angle(b)
    assert aa is not None and bb is not None and abs(abs(bb[0]-aa[0])-2.2)<.3
    c=a.copy();c[20,20]=0
    d,n=S.despeckle(c);assert n==1 and np.array_equal(d,a)
    assert np.array_equal(c[20:21,20:21],[[0]])

def test_revision_series_and_manifest_preserved(tmp_path):
    a=np.full((160,220),255,np.uint8);cv2.rectangle(a,(20,20),(180,140),0,2)
    b=a.copy();cv2.circle(b,(100,60),10,0,2)
    c=b.copy();cv2.circle(c,(140,100),10,0,2)
    paths=[]
    for i,im in enumerate((a,b,c)):
        p=tmp_path/f'{i}.png';Image.fromarray(im).save(p);paths.append(str(p))
    cache=tmp_path/'cache';cache.mkdir();(cache/'manifest.json').write_text('preserve',encoding='utf-8')
    z=process({'op':'revision_series','paths':paths,'folder':str(tmp_path),'baseline':True,'settings':{'auto':False}},cache)
    assert [(r['a'],r['b']) for r in z['rows']]==[(1,2),(2,3),(1,3)]
    assert all(r['status']=='Wykryto różnice' for r in z['rows'])
    assert (cache/'manifest.json').read_text()=='preserve'
    assert all((Path(z['path'])/f).exists() for f in ('rewizje.csv','rewizje.xlsx','rewizje.json','raport.html'))


def test_short_unmatched_segment_is_not_silently_removed():
    a=[np.array([[10.,10.],[10.05,10.]])]
    b=[np.array([[20.,20.],[30.,20.]])]
    for curves in (False,True):
        r,c=M.compare_segments(a,b,np.full((50,50,3),255,np.uint8),.2,curves)
        assert r.removed==1 and r.added==1 and c==0
