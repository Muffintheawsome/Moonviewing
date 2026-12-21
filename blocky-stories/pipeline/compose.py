import json, os, subprocess, sys
SC='/tmp/claude-0/s/693406363988/scratchpad'
name=sys.argv[1]
edl=json.load(open(f'{SC}/edl_{name}.json'))
caps=f'{SC}/vid/caps_{name}'; frames=f'{SC}/vid/sframes_{name}'
out=f'{SC}/vid/{name}_short.mp4'
VW,VH=1080,1920
CY=1392          # caption block top
args=['ffmpeg','-v','error','-y','-framerate','24','-i',f'{frames}/%05d.jpg']
idx=1
args+=['-i',f'{SC}/vid/scrim.png']; scrim_idx=idx; idx+=1
caplist=[]
for i,b in enumerate(edl['beats']):
    f=f'{caps}/{i:02d}.png'
    if b.get('text') and os.path.exists(f):
        args+=['-i',f]; caplist.append((idx,b['t0'],b['t0']+b['dur']-0.12)); idx+=1
args+=['-i',f'{caps}/title.png']; title_idx=idx; idx+=1
args+=['-i',f'{SC}/vid/mix_{name}.wav']; audio_idx=idx

# impact flashes
flash=[b['t0'] for b in edl['beats'] if b.get('flash')]
fexpr='+'.join([f"if(between(t,{t:.3f},{t+0.10:.3f}),0.55,0)" for t in flash]) or '0'

fc=[]
fc.append(f"[0:v]vignette=angle=PI/5.2:mode=forward,eq=brightness='{fexpr}':saturation=1.06,"
          f"unsharp=5:5:0.35[base]")
fc.append(f"[base][{scrim_idx}:v]overlay=0:{VH-640}[b2]")
cur='b2'
for n,(ii,t0,t1) in enumerate(caplist):
    fc.append(f"[{cur}][{ii}:v]overlay=0:{CY}:enable='between(t,{t0:.3f},{t1:.3f})'[c{n}]")
    cur=f'c{n}'
fc.append(f"[{cur}][{title_idx}:v]overlay=0:0:enable='between(t,0,2.25)'[vout]")
args+=['-filter_complex',';'.join(fc),'-map','[vout]','-map',f'{audio_idx}:a',
       '-c:v','libx264','-profile:v','high','-crf','19','-preset','medium','-pix_fmt','yuv420p',
       '-r','24','-c:a','aac','-b:a','192k','-movflags','+faststart','-shortest',out]
r=subprocess.run(args,capture_output=True)
if r.returncode!=0:
    print('FFMPEG FAIL'); print(r.stderr.decode()[-2500:]); sys.exit(1)
print('wrote',out, subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',out],
      capture_output=True).stdout.decode().strip())
