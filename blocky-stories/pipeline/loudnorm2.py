import json, subprocess, sys
src, dst = sys.argv[1], sys.argv[2]
r=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',src,'-af','loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json','-f','null','-'],capture_output=True,text=True).stderr
m=json.loads(r[r.rindex('{'):r.rindex('}')+1])
af=(f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
    f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
subprocess.run(['ffmpeg','-v','error','-y','-i',src,'-af',af,'-ar','48000','-ac','2',dst],check=True)
