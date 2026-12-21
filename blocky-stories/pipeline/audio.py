import json, sys, numpy as np, subprocess, os
SR=44100
SC='/tmp/claude-0/s/693406363988/scratchpad'
name=sys.argv[1]
edl=json.load(open(f'{SC}/edl_{name}.json'))
T=edl['total']; N=int(T*SR)+SR
rng=np.random.default_rng(7)
tt_all=np.arange(N)/SR

def noise(n, color='white'):
    x=rng.standard_normal(n)
    if color=='brown':
        x=np.cumsum(x); x/=(np.abs(x).max()+1e-9)
    return x
def band(x, lo, hi):
    X=np.fft.rfft(x); f=np.fft.rfftfreq(len(x), 1/SR)
    m=((f>=lo)&(f<=hi)).astype(float)
    k=max(1,int(len(m)*0.004)); m=np.convolve(m,np.ones(k)/k,mode='same')
    return np.fft.irfft(X*m, n=len(x))
def tone(freq, dur, kind='sine', gain=0.2, decay=True):
    n=int(dur*SR); t=np.arange(n)/SR
    w=np.sin(2*np.pi*freq*t) if kind=='sine' else np.sign(np.sin(2*np.pi*freq*t))
    e=np.exp(-t*(3.0/max(dur,0.05))) if decay else np.ones(n)
    return w*e*gain
def burst(dur, gain, lo, hi, color='white'):
    n=int(dur*SR); x=band(noise(n,color), lo, hi); t=np.arange(n)/SR
    return x/(np.abs(x).max()+1e-9)*np.exp(-t*(3.2/max(dur,0.05)))*gain
def put(buf, x, t, g=1.0):
    s=int(t*SR); e=min(len(buf), s+len(x))
    if s<len(buf) and e>s: buf[s:e]+=x[:e-s]*g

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
        n=int(1.6*SR); o=np.zeros(n)
        for i in range(8):
            s=int(i*0.13*SR); c=burst(0.55,0.15,900,2600)
            e=min(n,s+len(c))
            if e>s: o[s:e]+=c[:e-s]
        return o
    return np.zeros(1)

# ---------------- ambience beds ----------------
def ambience(kind, dur):
    n=int(dur*SR)
    if n<=0: return np.zeros(0)
    t=np.arange(n)/SR
    if kind=='space':
        x=band(noise(n),30,180)*0.9 + band(noise(n),200,900)*0.10
        return x/(np.abs(x).max()+1e-9)*0.050
    if kind=='cabin':
        x=band(noise(n),60,300)*0.9 + band(noise(n),1200,3000)*0.06
        return x/(np.abs(x).max()+1e-9)*0.055
    if kind=='room':
        x=band(noise(n),80,500) + band(noise(n),500,1800)*0.25
        return x/(np.abs(x).max()+1e-9)*0.050
    if kind in ('pad','sky'):
        x=band(noise(n),120,1800)*(0.7+0.3*np.sin(2*np.pi*0.13*t))
        return x/(np.abs(x).max()+1e-9)*0.060
    if kind=='wind':
        g=0.6+0.4*np.sin(2*np.pi*0.09*t)+0.2*np.sin(2*np.pi*0.23*t+1.1)
        x=band(noise(n),180,2600)*g
        return x/(np.abs(x).max()+1e-9)*0.075
    if kind=='sea':
        g=0.5+0.5*np.sin(2*np.pi*0.16*t)
        x=band(noise(n),200,2200)*g + band(noise(n),40,200)*0.4
        return x/(np.abs(x).max()+1e-9)*0.080
    if kind=='deck':
        x=band(noise(n),150,2000)*0.8 + band(noise(n),300,1100)*0.3
        return x/(np.abs(x).max()+1e-9)*0.060
    if kind=='shop':
        x=band(noise(n),70,420)
        return x/(np.abs(x).max()+1e-9)*0.040
    return np.zeros(n)

# ---------------- original score ----------------
MOOD={
 'apollo13': dict(root=73.42, scale=[0,3,7,10,12], bpm=92, arp=[0,7,12,15], warm=False),  # D minor
 'apollo11': dict(root=65.41, scale=[0,4,7,11,12], bpm=84, arp=[0,7,12,16], warm=True),   # C major
 'wright':   dict(root=98.00, scale=[0,4,7,9,12],  bpm=100, arp=[0,4,7,12], warm=True),   # G major
}
M=MOOD.get(name, MOOD['apollo13'])
music=np.zeros(N)
def nt(semi, base=None): return (base or M['root'])*2**(semi/12)

# chord plan over the runtime
if M['warm']: prog=[[0,7,12],[0,4,7,12],[-3,4,9],[0,4,7,12],[0,7,12,16]]
else:         prog=[[0,7],[0,3,7],[-2,5,10],[0,3,7,10],[0,7,12]]
seg=T/len(prog)
for i,ch in enumerate(prog):
    a,b2=i*seg, min(T,(i+1)*seg+0.9)
    s,e=int(a*SR),min(N,int(b2*SR)); n=e-s
    if n<=0: continue
    t=np.arange(n)/SR; out=np.zeros(n)
    for k,semi in enumerate(ch):
        f=nt(semi)*(1 if k==0 else 2)
        out+=np.sin(2*np.pi*f*t+k*0.7)*(0.17/(k+1))
        out+=np.sin(2*np.pi*f*2.002*t)*(0.045/(k+1))
        out+=np.sin(2*np.pi*f*0.5*t)*(0.05 if k==0 else 0)
    fi=int(min(1.1,(b2-a)/2)*SR); fade=np.ones(n)
    fade[:fi]=np.linspace(0,1,fi); fade[-fi:]=np.linspace(1,0,fi)
    music[s:e]+=out*fade
# arpeggio + percussion
beat=60/M['bpm']; k=0; t=0.0
body0, body1 = T*0.13, T*0.86
while t < T:
    if body0 < t < body1:
        semi=M['arp'][k % len(M['arp'])]
        put(music, tone(nt(semi)*4, 0.20,'sine',0.085), t)
        if k%2==0: put(music, burst(0.10,0.075,70,700,'brown'), t)      # kick
        if k%4==2: put(music, burst(0.055,0.035,3500,9000), t)          # hat
        if k%8==4: put(music, burst(0.17,0.055,900,4200), t)            # clap
    t+=beat/2; k+=1
# riser into the final act
rs=int(T*0.70*SR); rn=int(min(5.0, T*0.16)*SR)
if rn>0 and rs+rn<N:
    tr=np.arange(rn)/SR
    sweep=np.sin(2*np.pi*(160+np.cumsum(np.linspace(0,520,rn))/SR)*tr)
    music[rs:rs+rn]+=sweep*np.linspace(0,0.11,rn)
    music[rs:rs+rn]+=band(noise(rn),400,6000)*np.linspace(0,0.05,rn)
music*=0.52

# ---------------- voice, sfx, ambience, cut whooshes ----------------
voice=np.zeros(N); sfxb=np.zeros(N); amb=np.zeros(N)
for i,b in enumerate(edl['beats']):
    if b.get('text'):
        w=f"{SC}/vid/short_{name}/{i:02d}.wav"
        raw=subprocess.run(['ffmpeg','-v','error','-i',w,'-f','f32le','-ac','1','-ar',str(SR),'-'],
                           capture_output=True).stdout
        put(voice, np.frombuffer(raw,dtype=np.float32).copy(), b['t0']+0.12)
    for (kind,off) in b.get('sfx',[]):
        put(sfxb, SFX(kind), b['t0']+off)
    a=ambience(b.get('amb','room'), b['dur']+0.35)
    if len(a):
        f=int(0.3*SR); a[:f]*=np.linspace(0,1,f); a[-f:]*=np.linspace(1,0,f)
        put(amb, a, b['t0'])
    if i>0: put(sfxb, burst(0.5,0.16,300,5200), max(0,b['t0']-0.14))    # whoosh on every cut

# duck music + ambience under speech
sm=np.convolve(np.abs(voice), np.ones(int(0.22*SR))/int(0.22*SR), mode='same')
ref=np.percentile(sm[sm>0],70)+1e-6
duck=1.0-0.66*np.clip(sm/ref,0,1)
mix=voice + music*duck + sfxb*0.8 + amb*duck
peak=np.abs(mix).max(); mix=mix/peak*0.89 if peak>0 else mix
mix=np.tanh(mix*1.25)/np.tanh(1.25)
out=f'{SC}/vid/mix_{name}.wav'
subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(SR),'-ac','1','-i','-','-ac','2','-ar','48000',out],
               input=mix.astype(np.float32).tobytes())
print(f'mix {name}: {len(mix)/SR:.1f}s  music+{len(edl["beats"])} ambience beds + cut whooshes')
