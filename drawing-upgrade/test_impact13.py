from pathlib import Path
import numpy as np
from PIL import Image
import cv2
import pytest
import impact13 as I
from bridge import process

@pytest.mark.parametrize('old,new,category,prod',[
    ('M16','M20','Gwinty','Obróbka skrawaniem'),
    ('2x45°','3x45°','Fazowanie','Obróbka skrawaniem'),
    ('Ra 3,2','Ra 6,3','Chropowatość','Kontrola jakości'),
    ('50 H7','50 H8','Tolerancje','Kontrola jakości'),
    ('UT 100%','UT 50%','Badania NDT','Kontrola jakości'),
    ('HRC 40','HRC 50','Obróbka cieplna','Obróbka cieplna'),
    ('RAL 5010','RAL 7035','Powłoki','Malowanie / zabezpieczenia'),
    ('a4','a6','Spoiny','Spawanie'),
    ('S355J2','S690QL','Materiał','Zakupy / przygotowanie'),
    ('RHS 60x40','RHS 80x40','Grubość / profil','Cięcie / gięcie'),
    ('DEPTH 15','DEPTH 20','Głębokość','Obróbka skrawaniem'),
    ('ISO 2768','ISO 13920','Normy','Kontrola jakości'),
])
def test_classification(old,new,category,prod):
    z=I.classify({'old':old,'new':new})
    assert category in z['categories'] and prod in z['processes']
    assert z['priority']=='Do weryfikacji technicznej'

def test_no_guess_on_geometry():
    assert not I.classify({'type':'Dodano','added':100})['processes']
    assert not I.classify({'old':'A-0007','new':'A-0008'})['processes']

def test_session_review_requires_same_result(tmp_path):
    a=np.full((150,200),255,np.uint8);cv2.rectangle(a,(20,20),(180,130),0,2);b=a.copy();cv2.circle(b,(90,65),16,0,2)
    p,q=tmp_path/'a.png',tmp_path/'b.png'
    for path,im in ((p,a),(q,b)):Image.fromarray(im).save(path)
    cache=tmp_path/'cache'
    spec={'docs':[{'path':str(x)} for x in (p,q)],'settings':{'auto':False,'dpi':100}}
    d=process({'op':'compare',**spec},cache)
    assert d['results'][0]['changes'] and d['identity']
    rev={'identity':d['identity'],'reviewed':{'0:0':'irrelevant','99:99':True},'comments':{'0:0':'sprawdzony opis'}}
    saved=process({'op':'save_session','folder':str(tmp_path),'spec':spec,'review':rev},cache)
    loaded=process({'op':'load_session','path':saved['path']},cache)
    assert loaded['review']['reviewed']=={'0:0':'irrelevant'}
    again=process({'op':'compare',**loaded['spec'],'review':loaded['review']},cache)
    assert again['review_restore']['restored']
    assert again['review_restore']['comments']['0:0']=='sprawdzony opis'
    out=Path(process({'op':'export','folder':str(tmp_path),'reviewed':rev['reviewed'],'comments':rev['comments']},cache)['path'])
    assert 'Nieistotna' in (out/'weryfikacja.csv').read_text(encoding='utf-8-sig')
    assert (out/'wplyw_na_produkcje.csv').exists()
    changed=process({'op':'compare',**{**spec,'settings':{'auto':False,'dpi':160}},'review':rev},cache)
    assert not changed['review_restore']['restored']
    b[10:30,10:30]=0;Image.fromarray(b).save(q)
    with pytest.raises(ValueError):process({'op':'load_session','path':saved['path']},cache)


@pytest.mark.parametrize('k',[1,2,3])
def test_exact_quarter_turn_proof(k):
    import session10 as S
    import engine as E
    a=np.full((137,201),255,np.uint8);cv2.rectangle(a,(20,15),(180,103),0,2);cv2.circle(a,(51,44),11,0,2)
    b=np.pad(np.rot90(a,k),((9,17),(13,4)),constant_values=255)
    M,q,method=S.exact_translation(a,b)
    assert q==1 and np.array_equal(a,E.warp(b,M,a.shape))
    b[25,25]=127
    assert S.exact_translation(a,b) is None


def test_full_resolution_integer_refinement():
    import engine as E
    a=np.full((220,330),255,np.uint8);cv2.rectangle(a,(20,20),(310,190),0,1);cv2.line(a,(30,40),(250,160),0,1)
    b=a.copy();cv2.circle(b,(270,50),10,0,2);b=E.warp(b,E.shift(18,7),a.shape)
    M,ok=I.refine_integer_shift(a,b,E.shift(-17.7,-6.8),.95)
    assert ok and np.array_equal(M,E.shift(-18,-7))
    M2=E.shift(-18,-7,1.01)
    assert not I.refine_integer_shift(a,b,M2,.99)[1]
