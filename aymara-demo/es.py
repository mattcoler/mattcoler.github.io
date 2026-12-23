import ctypes as C, numpy as np
lib=C.CDLL('libespeak-ng.so.1')
class ID(C.Union): _fields_=[('number',C.c_int),('name',C.c_char_p),('string',C.c_char*8)]
class EV(C.Structure): _fields_=[('type',C.c_int),('uid',C.c_uint),('tp',C.c_int),('len',C.c_int),('ms',C.c_int),('sample',C.c_int),('ud',C.c_void_p),('id',ID)]
CB=C.CFUNCTYPE(C.c_int,C.POINTER(C.c_short),C.c_int,C.POINTER(EV))
buf=[];evs=[]
def cb(wav,n,ev):
    if n>0: buf.append(np.ctypeslib.as_array(wav,(n,)).copy())
    i=0
    while ev[i].type!=0:
        if ev[i].type==7: evs.append((ev[i].id.string.decode('utf8','replace'),ev[i].ms))
        i+=1
    return 0
cbf=CB(cb)
rate=lib.espeak_Initialize(2,0,None,1|2)
lib.espeak_SetSynthCallback(cbf)
lib.espeak_SetVoiceByName(b'qu')
lib.espeak_SetParameter(1,140,0)
def synth(text):
    buf.clear();evs.clear()
    b=text.encode()+b'\0'
    lib.espeak_Synth(b,C.c_size_t(len(b)),0,1,0,0x101,None,None)
    return (np.concatenate(buf) if buf else np.zeros(0,np.int16)), list(evs)
