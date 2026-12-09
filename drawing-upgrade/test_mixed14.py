import numpy as np
import cv2
import pytest
import pymupdf
import ezdxf
import engine as E
import mixed14 as M
import impact13 as I
from bridge import process

def seg(x,y,u,v):return np.array([[x,y],[u,v]],float)

def test_split_and_reversed_line_coverage():
    a=[seg(10,30,110,30)];b=[seg(70,30,10,30),seg(110,30,70,30)]
    r,c=M.compare_segments(a,b,np.full((180,180,3),255,np.uint8),.05)
    assert r.added==r.removed==0 and c==1
    r,c=M.compare_segments(a,[seg(10,30,75,30)],np.full((180,180,3),255,np.uint8),.05)
    assert r.removed==1 and r.added==0 and c<1
    r,c=M.compare_segments(a,[seg(10,31,110,31)],np.full((180,180,3),255,np.uint8),.1)
    assert r.removed==r.added==1 and c==0

def test_fullres_search_wrong_rounded_shift():
    a=np.full((230,350),255,np.uint8);cv2.rectangle(a,(20,20),(310,190),0,1);cv2.line(a,(30,40),(250,160),0,1)
    b=a.copy();cv2.circle(b,(270,50),10,0,2);b=E.warp(b,E.shift(18,7),a.shape)
    m,ok=I.refine_integer_shift(a,b,E.shift(-16.8,-7.6),.85)
    assert ok and np.array_equal(m,E.shift(-18,-7))
    m,ok=I.refine_integer_shift(a,b,E.shift(-18,-7),.85)
    assert not ok

def test_pdf_cad_end_to_end(tmp_path):
    d=ezdxf.new(units=4);m=d.modelspace()
    lines=[((0,0),(100,0)),((100,0),(100,60)),((100,60),(0,60)),((0,60),(0,0)),((10,15),(75,15))]
    for a,b in lines:m.add_line(a,b)
    cad=tmp_path/'shape.dxf';d.saveas(cad)
    doc=E.open_document(cad);im,T=doc.render(0,100,return_transform=True)
    H,W=im.shape
    pdf=tmp_path/'shape.pdf'
    def create_pdf(extra=False):
        with pymupdf.open() as p:
            page=p.new_page(width=W*72/100,height=H*72/100)
            def xy(v):return tuple((T[:,:2]@np.asarray(v)+T[:,2])*72/100)
            for a,b in lines[:-1]:page.draw_line(xy(a),xy(b),width=.4)
            page.draw_line(xy((10,15)),xy((45,15)),width=.4)
            page.draw_line(xy((45,15)),xy((75,15)),width=.4)
            if extra:page.draw_line(xy((20,30)),xy((60,30)),width=.4)
            p.save(pdf)
    create_pdf()
    spec={'op':'compare','docs':[{'path':str(x)} for x in (cad,pdf)],'settings':{'auto':False,'dpi':100,'vectorTolerance':.2}}
    result=process(spec,tmp_path/'cache')
    vector=[r for r in result['results'] if r['name'].startswith('Odcinki PDF/CAD')]
    assert len(vector)==1,result['note']
    assert vector[0]['added']==vector[0]['removed']==0,vector
    assert len(result['results'])>=2
    pdf.unlink();create_pdf(True)
    result=process(spec,tmp_path/'cache')
    vector=next(r for r in result['results'] if r['name'].startswith('Odcinki PDF/CAD'))
    assert vector['added']==1 and vector['removed']==0,vector
    spec['docs'].reverse()
    result=process(spec,tmp_path/'cache')
    vector=next(r for r in result['results'] if r['name'].startswith('Odcinki PDF/CAD'))
    assert vector['added']==0 and vector['removed']==1
