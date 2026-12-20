import json, os, subprocess, sys
SC='/tmp/claude-0/s/693406363988/scratchpad'
name=sys.argv[1]
edl=json.load(open(f'{SC}/edl_{name}.json'))
caps=f'{SC}/vid/caps_{name}'; frames=f'{SC}/vid/sframes_{name}'
out=f'{SC}/vid/{name}_short.mp4'
VW,VH=1080,1920; FW,FH=1080,608; FY=(VH-FH)//2; CY=FY+FH+96

args=['ffmpeg','-v','error','-y','-framerate','24','-i',f'{frames}/%05d.jpg']
inputs=[]; idx=1
for i,b in enumerate(edl['beats']):
    f=f'{caps}/{i:02d}.png'
    if b.get('text') and os.path.exists(f):
        args+=['-i',f]; inputs.append((idx,b['t0'],b['t0']+b['dur']-0.12,'cap')); idx+=1
t=f'{caps}/title.png'
args+=['-i',t]; title_idx=idx; idx+=1
args+=['-i',f'{SC}/vid/mix_{name}.wav']; audio_idx=idx

fc=[]
fc.append(f"[0:v]split=2[bg][fg]")
fc.append(f"[bg]scale={VW}:{VH}:force_original_aspect_ratio=increase,crop={VW}:{VH},gblur=sigma=34,eq=brightness=-0.16:saturation=0.75[bgb]")
fc.append(f"[fg]scale={FW}:{FH}[fgs]")
fc.append(f"[bgb][fgs]overlay=0:{FY}[base0]")
cur='base0'
for n,(ii,t0,t1,kind) in enumerate(inputs):
    fc.append(f"[{cur}][{ii}:v]overlay=0:{CY}:enable='between(t,{t0:.3f},{t1:.3f})'[v{n}]")
    cur=f'v{n}'
fc.append(f"[{cur}][{title_idx}:v]overlay=0:0:enable='between(t,0,2.25)'[vout]")
args+=['-filter_complex',';'.join(fc),'-map','[vout]','-map',f'{audio_idx}:a',
       '-c:v','libx264','-profile:v','high','-crf','19','-preset','medium','-pix_fmt','yuv420p',
       '-r','24','-c:a','aac','-b:a','192k','-movflags','+faststart','-shortest',out]
r=subprocess.run(args,capture_output=True)
if r.returncode!=0:
    print('FFMPEG FAIL'); print(r.stderr.decode()[-2500:]); sys.exit(1)
d=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration,size','-of','default=nw=1',out],capture_output=True).stdout.decode()
print('wrote',out); print(d.strip())
