import json, re, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
SC='/tmp/claude-0/s/693406363988/scratchpad'; V=SC+'/voices'
name=sys.argv[1]
edl=json.load(open(f'{SC}/edl_{name}.json'))
out=f'{SC}/vid/short_{name}'; os.makedirs(out,exist_ok=True)
VOICE={'narrator':('en_US-ryan-high.onnx',0.80),'lovell':('en_US-bryce-medium.onnx',0.84),
       'swigert':('en_US-joe-medium.onnx',0.82),'lousma':('en_US-lessac-medium.onnx',0.82),
       'armstrong':('en_US-bryce-medium.onnx',0.84),'aldrin':('en_US-kusal-medium.onnx',0.84),
       'duke':('en_US-joe-medium.onnx',0.82),'collins':('en_US-lessac-medium.onnx',0.82),
       'wilbur':('en_US-bryce-medium.onnx',0.86),'orville':('en_US-joe-medium.onnx',0.86)}
def norm(t):
    t=t.replace('\u2014',', ').strip().strip('"')
    return re.sub(r'\s+',' ',t)
def job(ib):
    i,b=ib
    if not b.get('text'): return (i,None)
    m,ls=VOICE[b['voice']]
    w=f'{out}/{i:02d}.wav'
    p=subprocess.run(['piper','-m',f'{V}/{m}','-f',w,'--length-scale',str(ls),'--sentence-silence','0.14'],
                     input=norm(b['text']).encode(),capture_output=True)
    if p.returncode!=0: return (i,None)
    d=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',w],
                           capture_output=True).stdout.decode().strip())
    return (i,round(d,3))
with ThreadPoolExecutor(max_workers=4) as ex:
    for i,d in ex.map(job,list(enumerate(edl['beats']))):
        edl['beats'][i]['adur']=d
# lay out the timeline: each beat = audio + gap, or an explicit hold
t=0.0; total_speech=0
for i,b in enumerate(edl['beats']):
    dur = b.get('hold') or max((b['adur'] or 0) + 0.5, 3.0)
    b['t0']=round(t,3); b['dur']=round(dur,3); t+=dur
    total_speech += b.get('adur') or 0
edl['total']=round(t+0.5,3)
json.dump(edl,open(f'{SC}/edl_{name}.json','w'),indent=1)
print(f"beats {len(edl['beats'])}  speech {total_speech:.1f}s  total runtime {edl['total']:.1f}s")
for b in edl['beats']: print(f"  s{b['scene']}@{b['at']:>5}  t={b['t0']:>6}  dur={b['dur']:>5}  {(b['text'] or '[hold]')[:52]}")
