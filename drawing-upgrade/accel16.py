"""Experimental OpenCL path: always verify against exact CPU masks.
Do not claim hardware acceleration from a UMat alone."""
import time
import numpy as np
import cv2

def cpu_masks(ia,ib):
    k=cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))
    return (ib>0)&(cv2.dilate(ia,k)==0),(ia>0)&(cv2.dilate(ib,k)==0)

def umat_masks(ia,ib):
    k=cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))
    a,b=cv2.UMat(ia),cv2.UMat(ib)
    da,db=cv2.dilate(a,k),cv2.dilate(b,k)
    added=cv2.bitwise_and(b,cv2.compare(da,0,cv2.CMP_EQ)).get()>0
    removed=cv2.bitwise_and(a,cv2.compare(db,0,cv2.CMP_EQ)).get()>0
    return added,removed

def verify_opencl(ia,ib):
    t=time.perf_counter();a,b=cpu_masks(ia,ib);cpu=(time.perf_counter()-t)*1000
    if not cv2.ocl.haveOpenCL():return a,b,'OpenCL niedostępne – CPU.'
    prior=cv2.ocl.useOpenCL()
    try:
        cv2.ocl.setUseOpenCL(True)
        if not cv2.ocl.useOpenCL():return a,b,'Brak aktywnego OpenCL – CPU.'
        dev=cv2.ocl.Device_getDefault()
        if not (dev.type() & cv2.ocl.Device_TYPE_GPU):return a,b,'OpenCL bez urządzenia GPU – CPU.'
        # Include upload, download, and warm-up overhead, report verified masks.
        t=time.perf_counter();x,y=umat_masks(ia,ib);ms=(time.perf_counter()-t)*1000
        if not (np.array_equal(a,x) and np.array_equal(b,y)):return a,b,'OpenCL niezgodne z CPU – odrzucono wynik.'
        return a,b,f'OpenCL GPU {dev.name()}: CPU {cpu:.1f} ms, GPU {ms:.1f} ms; maski zgodne. Tryb walidacyjny, zachowano CPU.'
    except Exception as e:return a,b,'OpenCL niedostępne/błąd – CPU: '+str(e)[:160]
    finally:cv2.ocl.setUseOpenCL(prior)
