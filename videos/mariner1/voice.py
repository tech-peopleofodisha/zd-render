import json, os, numpy as np, soundfile as sf, sys
HERE = os.path.dirname(os.path.abspath(__file__)); TTS = os.environ.get("KOKORO_DIR", "tts")
from kokoro_onnx import Kokoro
SR=24000; SPEED=float(sys.argv[1]) if len(sys.argv)>1 else 1.25
k = Kokoro(f"{TTS}/kokoro-v1.0.onnx", f"{TTS}/voices-v1.0.bin")
# each sentence = list of caption chunks; "say" overrides how a chunk is spoken
S = [
 [("In 1962,","In nineteen sixty-two,"),"one tiny line","missing from","a math formula","doomed a NASA rocket."],
 ["Mariner 1 was",("America's first","America's first"),"mission to Venus."],
 ["But minutes","after liftoff,","the rocket started","veering off course."],
 ["A safety officer","had seconds to decide,","so he blew it up."],
 ["Investigators later","found the cause."],
 ["When the guidance","equations were","copied by hand,","a small bar","over one letter","was left out."],
 ["Without it,","the computer","overreacted and","steered the rocket","the wrong way."],
 ["It's remembered as","the most expensive","hyphen in history."],
]
parts=[]; chunks=[]; t=0.0; sent=[]
for si,s in enumerate(S):
    show=[c[0] if isinstance(c,tuple) else c for c in s]; say=[c[1] if isinstance(c,tuple) else c for c in s]
    a,_=k.create(" ".join(say).replace("Mariner 1","Mariner One"), voice="am_michael", speed=SPEED, lang="en-us")
    a=np.asarray(a,np.float32); idx=np.where(np.abs(a)>0.01)[0]; a=a[max(0,idx[0]-240):idx[-1]+480]; L=len(a)/SR
    w=[len(c)+1 for c in say]; acc=0; sent.append(round(t,3))
    for c,wi in zip(show,w):
        chunks.append(dict(text=c,t0=round(t+L*acc/sum(w),3),s=si)); acc+=wi
    gap=0.10; parts+=[a,np.zeros(int(gap*SR),np.float32)]; t+=L+gap
tail=0.7; v=np.concatenate(parts+[np.zeros(int(tail*SR),np.float32)])
sf.write(f"{HERE}/vo.wav",v,SR)
words=sum(len(c["text"].split()) for c in chunks)
json.dump(dict(dur=round(len(v)/SR,3),sent=sent,chunks=chunks),open(f"{HERE}/timing.json","w"),indent=1)
print(len(chunks),"chunks",words,"words",round(len(v)/SR,2),"s", round(words/(t),2),"wps", sent)
