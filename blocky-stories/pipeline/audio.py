import json, sys, numpy as np, subprocess, os
SR=44100
SC='/tmp/claude-0/s/693406363988/scratchpad'
name=sys.argv[1]
edl=json.load(open(f'{SC}/edl_{name}.json'))
T=edl['total']; N=int(T*SR)+SR
rng=np.random.default_rng(7)

def env(n, a, d, s=1.0, r=0.2):
    e=np.ones(n); ai=int(a*SR); ri=int(r*SR)
    if ai: e[:ai]=np.linspace(0,1,ai)
    if ri and ri<n: e[-ri:]=np.linspace(1,0,ri)
    return e
def noise(n, color='white'):
    x=rng.standard_normal(n)
    if color=='brown':
        x=np.cumsum(x); x/= (np.abs(x).max()+1e-9)
    return x
def band(x, lo, hi):
    X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x), 1/SR)
    m=((f>=lo)&(f<=hi)).astype(float)
    k=max(1,int(len(m)*0.004)); m=np.convolve(m,np.ones(k)/k,mode='same')
    return np.fft.irfft(X*m, n=len(x))
def tone(freq, dur, kind='sine', gain=0.2, decay=True):
    n=int(dur*SR); t=np.arange(n)/SR
    w=np.sin(2*np.pi*freq*t) if kind=='sine' else np.sign(np.sin(2*np.pi*freq*t))
    e=np.exp(-t*(3.0/max(dur,0.05))) if decay else env(n,0.01,0,1,0.05)
    return w*e*gain
def burst(dur, gain, lo, hi, color='white'):
    n=int(dur*SR); x=band(noise(n,color), lo, hi)
    t=np.arange(n)/SR
    return x/(np.abs(x).max()+1e-9)*np.exp(-t*(3.2/max(dur,0.05)))*gain

def SFX(kind):
    if kind=='boom':   return burst(1.8,0.9,40,600,'brown')
    if kind=='rumble': return burst(2.6,0.5,30,260,'brown')
    if kind=='radio':  return burst(0.35,0.30,1800,4200)
    if kind=='click':  return tone(900,0.04,'square',0.25)
    if kind=='splash': return burst(1.3,0.5,300,2500)
    if kind=='whoosh': return burst(0.9,0.28,200,3000)
    if kind=='engine': return burst(2.5,0.38,60,900,'brown')
    if kind=='chime':
        a=tone(880,0.9,'sine',0.22); b=tone(1320,1.1,'sine',0.17)
        n=max(len(a),int(0.16*SR)+len(b)); o=np.zeros(n); o[:len(a)]+=a; o[int(0.16*SR):int(0.16*SR)+len(b)]+=b
        return o
    if kind=='beep2':
        a=tone(2525,0.22,'sine',0.16); n=int(0.33*SR)+len(a); o=np.zeros(n); o[:len(a)]+=a; o[int(0.33*SR):]+=a
        return o
    if kind=='cheer':
        n=int(1.4*SR); o=np.zeros(n)
        for i in range(6):
            s=int(i*0.13*SR); c=burst(0.5,0.16,900,2600); o[s:s+len(c)]+=c[:max(0,n-s)]
        return o
    return np.zeros(1)

def put(buf, x, t, g=1.0):
    s=int(t*SR); e=min(len(buf), s+len(x))
    if s<len(buf): buf[s:e]+=x[:e-s]*g

# ---------------- original score: D minor, tense -> resolve ----------------
music=np.zeros(N); t=np.arange(N)/SR
def nt(semi, base=73.42):  # D2
    return base*2**(semi/12)
# sub drone follows a 3-part harmonic plan
plan=[(0.0,10.0,[0,7]), (10.0,32.0,[0,3,7]), (32.0,40.0,[-2,5,10]), (40.0,T,[0,4,7,12])]
for (a,b,ch) in plan:
    s,e=int(a*SR),min(N,int(b*SR)); n=e-s
    if n<=0: continue
    seg=np.zeros(n); tt=np.arange(n)/SR
    for k,semi in enumerate(ch):
        f=nt(semi)*(1 if k==0 else 2)
        seg+=np.sin(2*np.pi*f*tt+k)*(0.16/(k+1))
        seg+=np.sin(2*np.pi*f*2*tt)*(0.04/(k+1))
    fade=np.ones(n); fi=int(min(1.2,b-a)*SR)
    fade[:fi]=np.linspace(0,1,fi); fade[-fi:]=np.linspace(1,0,fi)
    music[s:e]+=seg*fade
# pulse: eighth notes, enters at the explosion, drives the middle
bpm=92; beat=60/bpm
k=0; tt=0.0
while tt < T:
    if 6.5 < tt < 40.0:
        g=0.30 if tt<32 else 0.42
        put(music, tone(nt(0)*2,0.14,'sine',g*0.5), tt)
        if k%2==0: put(music, burst(0.09,0.05,120,900,'brown'), tt)   # soft kick
        if k%4==2: put(music, burst(0.05,0.028,4000,9000), tt)        # hat
    tt+=beat/2; k+=1
# tension riser into the splashdown
rs=int(33*SR); rn=int(5.5*SR); tr=np.arange(rn)/SR
music[rs:rs+rn]+=np.sin(2*np.pi*(180+np.cumsum(np.linspace(0,420,rn))/SR)*tr)*np.linspace(0,0.10,rn)
music*=0.5

# ---------------- voice + sfx ----------------
voice=np.zeros(N); sfxb=np.zeros(N)
for i,b in enumerate(edl['beats']):
    if b.get('text'):
        w=f"{SC}/vid/short_{name}/{i:02d}.wav"
        raw=subprocess.run(['ffmpeg','-v','error','-i',w,'-f','f32le','-ac','1','-ar',str(SR),'-'],
                           capture_output=True).stdout
        a=np.frombuffer(raw,dtype=np.float32).copy()
        put(voice, a, b['t0']+0.12, 1.0)
    for (kind,off) in b.get('sfx',[]):
        put(sfxb, SFX(kind), b['t0']+off, 1.0)

# duck the music under speech
envv=np.abs(voice); win=int(0.22*SR)
sm=np.convolve(envv, np.ones(win)/win, mode='same')
duck=1.0-0.68*np.clip(sm/ (np.percentile(sm[sm>0],70)+1e-6),0,1)
mix=voice*1.0 + music*duck + sfxb*0.75
peak=np.abs(mix).max(); mix=mix/peak*0.89 if peak>0 else mix
# gentle limiter
mix=np.tanh(mix*1.25)/np.tanh(1.25)
out=f'{SC}/vid/mix_{name}.wav'
subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(SR),'-ac','1','-i','-','-ac','2','-ar','48000',out],
               input=mix.astype(np.float32).tobytes())
print('mix written', out, f'{len(mix)/SR:.1f}s')
