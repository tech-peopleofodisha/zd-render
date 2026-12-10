import json, os, numpy as np, soundfile as sf, sys
HERE = os.path.dirname(os.path.abspath(__file__)); TTS = os.environ.get("KOKORO_DIR", "tts")
from kokoro_onnx import Kokoro
SR=24000; SPEED=float(sys.argv[1]) if len(sys.argv)>1 else 1.25
k = Kokoro(f"{TTS}/kokoro-v1.0.onnx", f"{TTS}/voices-v1.0.bin")
# each sentence = list of caption chunks; "say" overrides how a chunk is spoken
S = [
 [("In 1999,","In nineteen ninety-nine,"),"this man stepped out","for a cigarette."],
 ["He got out",("41 hours later.","forty-one hours later.")],
 ["Friday night,",("around 11,","around eleven,"),"in a New York","office tower."],
 ["On the ride","back up,","the lights blinked."],
 ["Then the elevator","stopped."],
 ["He pressed","the intercom.","No answer."],
 ["He pulled the","alarm button out,","so it rang","nonstop."],
 ["Nobody came."],
 ["He pried","the doors open.","Just a wall."],
 ["The ceiling hatch","was locked."],
 ["A security camera","filmed all of it."],
 ["On the same tape,","men did maintenance","in other elevators."],
 ["No one seemed","to wonder about his."],
 ["He smoked","every cigarette he had,","and lay still","for hours."],
 ["On Sunday afternoon,","a voice finally","came through:"],
 ["Is there someone in there?"],
 ["He never found out","why it stopped."],
]
parts=[]; chunks=[]; t=0.0; sent=[]
for si,s in enumerate(S):
    show=[c[0] if isinstance(c,tuple) else c for c in s]; say=[c[1] if isinstance(c,tuple) else c for c in s]
    a,_=k.create(" ".join(say), voice="am_michael", speed=SPEED, lang="en-us")
    a=np.asarray(a,np.float32); idx=np.where(np.abs(a)>0.01)[0]; a=a[max(0,idx[0]-240):idx[-1]+480]; L=len(a)/SR
    w=[len(c)+1 for c in say]; acc=0; sent.append(round(t,3))
    for c,wi in zip(show,w):
        chunks.append(dict(text=c,t0=round(t+L*acc/sum(w),3),s=si)); acc+=wi
    gap=0.16; parts+=[a,np.zeros(int(gap*SR),np.float32)]; t+=L+gap
tail=0.7; v=np.concatenate(parts+[np.zeros(int(tail*SR),np.float32)])
sf.write(f"{HERE}/vo.wav",v,SR)
words=sum(len(c["text"].split()) for c in chunks)
json.dump(dict(dur=round(len(v)/SR,3),sent=sent,chunks=chunks),open(f"{HERE}/timing.json","w"),indent=1)
print(len(chunks),"chunks",words,"words",round(len(v)/SR,2),"s", round(words/(t),2),"wps", sent)
