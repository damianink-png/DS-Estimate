from pathlib import Path
import base64,xml.etree.ElementTree as ET
import cv2,numpy as np,pytest
import pymupdf as fitz
import detail16 as D
import accel16 as G
from bridge import process

def make_pdf(path,variant=0):
    with fitz.open() as d:
        p=d.new_page(width=420,height=300)
        p.draw_rect(fitz.Rect(20,20,400,280),width=.7)
        p.insert_text((40,60),'TEST DRAWING',fontsize=12)
        p.draw_circle((110,100),20+variant,width=.7)
        sh=p.new_shape();sh.draw_polyline([(200,130),(208,130),(208,122),(200,130)]);sh.finish(width=.5);sh.commit()
        p.insert_text((210,130),'a'+str(4+variant),fontsize=8)
        d.save(path)

def test_native_svg_and_tile_and_source_hash(tmp_path):
    a,b=tmp_path/'a.pdf',tmp_path/'b.pdf';make_pdf(a);make_pdf(b,2)
    cache=tmp_path/'cache';result=process({'op':'compare','docs':[{'path':str(x)} for x in (a,b)],'settings':{'auto':False,'dpi':100}},cache)
    assert result['results'][0]['layer']
    region=[25,25,220,220]
    z=process({'op':'source_detail','index':0,'region':region,'mode':'vector'},cache)
    for side in ('a','b'):
        obj=z[side];assert obj['kind']=='vector',obj['note']
        root=ET.fromstring(base64.b64decode(obj['src'].split(',',1)[1]))
        assert root.tag.endswith('svg') and root.attrib['viewBox']!='0 0 420 300'
        assert any(t.tag.endswith('path') for t in root.iter())
    z=process({'op':'source_detail','index':0,'region':region,'mode':'tile'},cache)
    for side in ('a','b'):
        obj=z[side];assert obj['kind']=='tile' and max(obj['width'],obj['height'])<=2052
    b.unlink();make_pdf(b,4)
    with pytest.raises(ValueError):process({'op':'source_detail','index':0,'region':region,'mode':'vector'},cache)

def test_svg_rejects_external_and_active():
    class Fake:
        def get_svg_image(self,text_as_path):
            return '<svg xmlns="http://www.w3.org/2000/svg"><script>bad()</script></svg>'
    with pytest.raises(ValueError):D.safe_pdf_svg(Fake(),(0,0,20,20))
    class External:
        def get_svg_image(self,text_as_path):
            return '<svg xmlns="http://www.w3.org/2000/svg"><image href="https://example.com/a.png"/></svg>'
    with pytest.raises(ValueError):D.safe_pdf_svg(External(),(0,0,20,20))

def test_inverse_rotated_source_crop():
    layer={'matrices':[[[0,-1,50],[1,0,10]],[[1,0,0],[0,1,0]]],'crop':[[100,200,140,250],[0,0,100,100]]}
    box=D.source_box(layer,0,[30,15,40,25])
    assert np.allclose(box,[105,210,115,220]),box

def test_weld_candidate_change(tmp_path):
    a,b=tmp_path/'a.pdf',tmp_path/'b.pdf';make_pdf(a);make_pdf(b,2)
    result=process({'op':'compare','docs':[{'path':str(x)} for x in (a,b)],'settings':{'auto':False,'dpi':100}},tmp_path/'cache')
    hints=[x for x in result['annotations'] if 'trójkątny symbol' in x['field']]
    assert len(hints)==1 and 'a4' in hints[0]['old'] and 'a6' in hints[0]['new'],result['note']

def test_gdt_candidate(tmp_path):
    from matplotlib import font_manager
    font=str(font_manager.findfont('DejaVu Sans'))
    paths=[]
    for i,val in enumerate(('0,10','0,05')):
        p=tmp_path/f'{i}.pdf';paths.append(p)
        with fitz.open() as d:
            page=d.new_page(width=200,height=100);page.draw_rect(fitz.Rect(20,20,125,40))
            page.insert_font(fontname='DSFont',fontfile=font)
            page.insert_text((23,34),'∥ '+val+' A',fontname='DSFont',fontsize=10);d.save(p)
    from types import SimpleNamespace
    docs=[SimpleNamespace(kind='pdf',path=p) for p in paths]
    rows,note=D.symbol_changes(docs,[0,0])
    assert any('GD&T' in r['field'] and '0,10' in r['old'] and '0,05' in r['new'] for r in rows),rows

def test_gpu_fallback_and_umat_parity(monkeypatch):
    a=np.zeros((120,180),np.uint8);b=a.copy();cv2.line(a,(20,20),(90,90),1,1);cv2.circle(b,(90,65),16,1,1)
    x,y=G.cpu_masks(a,b);u,v=G.umat_masks(a,b)
    assert np.array_equal(x,u) and np.array_equal(y,v)
    monkeypatch.setattr(cv2.ocl,'haveOpenCL',lambda:False)
    u,v,note=G.verify_opencl(a,b)
    assert 'CPU' in note and np.array_equal(x,u) and np.array_equal(y,v)

def test_cad_vector_detail(tmp_path):
    import ezdxf
    d=ezdxf.new(units=4);d.modelspace().add_line((0,0),(100,60));d.modelspace().add_circle((20,30),10)
    path=tmp_path/'a.dxf';d.saveas(path)
    import engine as E
    doc=E.open_document(path);im=doc.render(0,100)
    z=D.cad_detail(doc,0,100,(0,0,im.shape[1],im.shape[0]))
    assert z['kind']=='vector'
    root=ET.fromstring(base64.b64decode(z['src'].split(',',1)[1]))
    assert any(t.tag.endswith('polyline') for t in root.iter())


@pytest.mark.parametrize('rotation',[0,90])
@pytest.mark.parametrize('tol',[0,1,3])
def test_pdf_tiles_match_full_render(tmp_path,rotation,tol):
    paths=[]
    for i in range(2):
        p=tmp_path/f'{i}.pdf';paths.append(p)
        with fitz.open() as d:
            page=d.new_page(width=201.3,height=133.7)
            page.draw_line((12.3,25.1),(185.3,118.4),width=.35)
            page.draw_rect(fitz.Rect(20,20,180,120),width=.5)
            page.insert_text((23,38),'M16' if i==0 else 'M20',fontsize=12)
            if i:page.draw_circle((95,66),12,width=.6)
            page.set_rotation(rotation);d.save(p)
    import pypdfium2 as pdfium
    with pdfium.PdfDocument(str(paths[0])) as a,pdfium.PdfDocument(str(paths[1])) as b:
        pa,pb=a[0],b[0]
        try:
            r=D.tiled_pages(pa,pb,200,tol,128)
            z=200/72.
            def mask(p):
                x=p.render(scale=z,grayscale=True)
                try:return (np.array(x.to_pil().convert('L'))<200).astype(np.uint8)
                finally:x.close()
            ia,ib=mask(pa),mask(pb)
            ad=(ib>0)&(cv2.distanceTransform(1-ia,cv2.DIST_L2,5)>tol)
            rm=(ia>0)&(cv2.distanceTransform(1-ib,cv2.DIST_L2,5)>tol)
            assert r['tiles']>1 and r['added']==ad.sum() and r['removed']==rm.sum(),r
            assert D.tiled_pages(pa,pa,200,tol,128)['changedTiles']==0
        finally:pa.close();pb.close()

def test_tiled_requires_same_page_geometry():
    import pypdfium2 as pdfium
    with fitz.open() as a,fitz.open() as b:
        a.new_page(width=200,height=100);b.new_page(width=200,height=101)
        with pdfium.PdfDocument(a.tobytes()) as x,pdfium.PdfDocument(b.tobytes()) as y:
            pa,pb=x[0],y[0]
            try:
                with pytest.raises(ValueError):D.tiled_pages(pa,pb)
            finally:pa.close();pb.close()


def test_mixed_selected_views(tmp_path):
    import mixed14 as M
    import engine as E
    import ezdxf
    d=ezdxf.new(units=4);lay=d.modelspace()
    lines=[((0,0),(100,0)),((100,0),(100,60)),((100,60),(0,60)),((0,60),(0,0)),((10,15),(75,15))]
    for a,b in lines:lay.add_line(a,b)
    cad=tmp_path/'shape.dxf';d.saveas(cad);doc=E.open_document(cad);im,T=doc.render(0,100,return_transform=True);H,W=im.shape
    pdf=tmp_path/'shape.pdf'
    with fitz.open() as p:
        page=p.new_page(width=(W+100)*72/100,height=(H+100)*72/100)
        def xy(v):return tuple((T[:,:2]@np.asarray(v)+T[:,2]+[50,50])*72/100)
        for a,b in lines:page.draw_line(xy(a),xy(b),width=.4)
        page.insert_text((5,20),'Outside selected view');p.save(pdf)
    docs=[doc,E.open_document(pdf)]
    imgs=[im,docs[1].render(0,100)]
    region=[(0,0,W,H),(50,50,W+50,H+50)]
    r=E.compare(imgs[0],imgs[1][50:H+50,50:W+50],name='Rzut 1',auto=False,tolerance=1)
    result,note=M.mixed_compare(docs,[0,0],imgs,r,100,.2,curves=True,region=region)
    assert result.name.endswith('Rzut 1') and result.added==result.removed==0,note
    # Run the same pair through the bridge using differently padded crops.
    pair = [[0, 0, W, H], [40, 45, W+60, H+50]]
    anchors = [[[20, 20], [100, 100]], [[70, 70], [150, 150]]]
    manual = process({
        'op': 'compare', 'docs': [{'path': str(path)} for path in (cad, pdf)],
        'settings': {'dpi': 100, 'vectorTolerance': .2},
        'pairs': [pair], 'viewPoints': [anchors],
    }, tmp_path / 'cache')
    vector = next(r for r in manual['results'] if r['name'].startswith('Odcinki PDF/CAD'))
    assert manual['results'][1]['method'] == 'wyrównanie ręczne'
    assert vector['added'] == vector['removed'] == 0, manual['note']
    seg=M.clip_region([np.array([[-10.,5.],[20.,5.]])],(0,0,10,10))
    assert np.allclose(seg[0],[[0,5],[10,5]])
