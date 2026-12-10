import numpy as np
import cv2
import pymupdf
from bridge import process
from pathlib import Path
import advisory11 as A

def make_table(path,qty):
    with pymupdf.open() as d:
        p=d.new_page(width=400,height=220)
        for x in (20,80,240,330):p.draw_line((x,30),(x,110))
        for y in (30,60,85,110):p.draw_line((20,y),(330,y))
        for y,row in [(48,('ITEM','PART','QTY')),(77,('1','PLATE',str(qty))),(102,('2','BOLT','4'))]:
            for x,t in zip((28,88,248),row):p.insert_text((x,y),t,fontsize=11)
        d.save(path)

def test_bom_changes(tmp_path):
    a,b=tmp_path/'a.pdf',tmp_path/'b.pdf';make_table(a,2);make_table(b,3)
    d=process({'op':'compare','docs':[{'path':str(x)} for x in (a,b)],'settings':{'auto':False,'dpi':100}},tmp_path/'cache')
    rows=[r for r in d['annotations'] if r['field'].startswith('BOM')]
    assert len(rows)==1 and rows[0]['field']=='BOM poz. 1' and rows[0]['old'].endswith('2') and rows[0]['new'].endswith('3'),rows
    assert any(r['added'] or r['removed'] for r in d['results'])

def test_scan_filter_does_not_remove_isolated_feature():
    a=np.full((220,250),255,np.uint8);b=a.copy()
    for x in range(-50,180,5):
        cv2.line(a,(x,0),(x+100,100),0,1);cv2.line(b,(x+1,0),(x+101,100),0,1)
    cv2.circle(b,(180,175),10,0,2)
    c,n=A.scan_filter(a,b,8)
    assert n>0
    assert np.array_equal(c[150:200,155:205],b[150:200,155:205])
    assert np.count_nonzero(c!=a)<np.count_nonzero(b!=a)

def test_scan_auxiliary_preserves_full_result(tmp_path):
    from PIL import Image
    a=np.full((220,250),255,np.uint8);b=a.copy()
    cv2.rectangle(a,(20,20),(200,180),0,2);b=a.copy();cv2.circle(b,(120,110),10,0,2)
    p,q=tmp_path/'a.png',tmp_path/'b.png'
    Image.fromarray(a).save(p);Image.fromarray(b).save(q)
    d=process({'op':'compare','docs':[{'path':str(x)} for x in (p,q)],'settings':{'auto':False,'scanHatch':True}},tmp_path/'cache')
    assert d['results'][0]['added']>0
    assert any(r['name'].startswith('Filtr skanu') and r['layer'] is None for r in d['results']),d['note']


def test_bom_uses_stable_part_number_when_position_changes(monkeypatch):
    first = {'26': {'Part No.':'PART-A', 'Finish':'Paint'}}
    second = {'4': {'Part No.':'PART-A', 'Finish':'NA'}, '26': {'Part No.':'PART-B'}}
    monkeypatch.setattr(A, 'bom_rows', lambda path,_,cells: (first if path==1 else second, set()))
    from types import SimpleNamespace
    rows,_ = A.bom_changes([SimpleNamespace(path=1),SimpleNamespace(path=2)],[0,0])
    assert [r['field'] for r in rows] == ['BOM poz. 26 → 4','BOM poz. 26']
    assert rows[0]['old']=='Pozycja: 26 | Finish: Paint'
    assert rows[1]['old']=='' and rows[1]['new']=='Part No.: PART-B'


def test_view_caption_description_takes_precedence_over_reused_label():
    box = (0,0,20,10)
    old = {'C-C': ('1:5',box,'hollow square profile'),
           'B-B': ('1:5',box,'head plate')}
    new = {'A-A': ('1:4',box,'hollow square profile'),
           'B-B': ('1:4',box,'corner plate')}
    assert A.match_view_captions(old,new)==[('C-C','A-A',True)]

def test_bom_quantity_is_not_reported_as_a_drawing_dimension(tmp_path):
    paths = [tmp_path/'a.pdf', tmp_path/'b.pdf']
    for path, value in zip(paths, (100, 105)):
        make_table(path, value)
        with pymupdf.open(path) as pdf:
            # The same literal value is also a real dimension outside the table.
            pdf[0].insert_text((50, 180), str(value))
            pdf.saveIncr()
    data = process({'op':'compare_page', 'docs':[{'path':str(p)} for p in paths],
                    'settings':{'auto':False,'autoViews':False,'dpi':100}}, tmp_path/'cache')
    qty = [row for row in data['annotations'] if row['field'] == 'BOM poz. 1']
    assert len(qty) == 1 and qty[0]['fields'] == [{'name':'QTY','old':'100','new':'105'}]
    dims = [row for row in data['located'] if row['category'] == 'Możliwy wymiar']
    assert [(row['old'], row['new']) for row in dims] == [('100', '105')]
    assert dims[0]['rects'][0][1] > 150
