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


def test_dense_sheet_keeps_one_changed_dimension(tmp_path):
    from types import SimpleNamespace
    import engine

    docs = []
    for side in range(2):
        path = tmp_path / f'dense-{side}.pdf'
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=1200, height=800)
            writer = pymupdf.TextWriter(page.rect)
            for i in range(1500):
                point = (10 + 35 * (i % 32), 14 + 16 * (i // 32))
                writer.append(point, '105' if side and i == 1499 else '100', fontsize=7)
            writer.write_text(page)
            pdf.save(path)
        docs.append(engine.open_document(path))
    image = np.empty((800, 1200), np.uint8)
    identity = engine.shift(0, 0)
    raster = SimpleNamespace(transform_a=identity, transform_b=identity)
    rows = R.located_pdf_changes(docs, [0, 0], [image, image], [raster], [], [[], []])
    assert [(row['old'], row['new']) for row in rows] == [('100', '105')]


def test_rotated_dimension_with_aligned_pages(tmp_path):
    import engine
    from types import SimpleNamespace

    docs, shapes, transforms = [], [], []
    for side, rotation in enumerate((0, 90)):
        path = tmp_path / f'rotated-{side}.pdf'
        with pymupdf.open() as pdf:
            page = pdf.new_page(width=240, height=160)
            page.insert_text((50, 80), ('100', '105')[side])
            page.set_rotation(rotation)
            m = page.derotation_matrix
            transforms.append(np.array([[m.a, m.c, m.e], [m.b, m.d, m.f]]))
            shapes.append(np.empty((int(page.rect.height), int(page.rect.width)), np.uint8))
            pdf.save(path)
        docs.append(engine.open_document(path))
    raster = SimpleNamespace(transform_a=transforms[0], transform_b=transforms[1])
    rows = R.located_pdf_changes(docs, [0, 0], shapes, [raster], [], [[], []])
    assert [(row['old'], row['new']) for row in rows] == [('100', '105')]


def test_nearby_labels_match_exhaustive_reference():
    rng = np.random.default_rng(42)
    for count_a, count_b in [(1, 1), (12, 19), (80, 51)]:
        def labels(count):
            return [({'id': i, 'size': 10, 'color': 0}, point, np.array([1., 0.]))
                    for i, point in enumerate(rng.integers(0, 60, size=(count, 2)))]
        a, b = labels(count_a), labels(count_b)
        distances = np.linalg.norm(np.array([x[1] for x in a])[:, None] -
                                   np.array([x[1] for x in b]), axis=2)
        distances[distances > 12.5] = np.inf
        expected = []
        for i, row in enumerate(distances):
            j = row.argmin()
            if not np.isfinite(row[j]) or distances[:, j].argmin() != i:
                continue
            alternatives = np.r_[np.delete(row, j), np.delete(distances[:, j], i)]
            if alternatives.min(initial=np.inf) >= row[j] + 3:
                expected.append((i, j))
        assert [(a['id'], b['id']) for a, b in R.nearby_label_pairs(a, b)] == expected
