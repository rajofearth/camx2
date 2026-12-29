import subprocess,json,pathlib,hashlib,sys
src=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else 'nasa-50s-full-detail.mp4').resolve()
assert hashlib.sha256(src.read_bytes()).hexdigest()=='4261630f6329cd83f38053fb2bca36e0e3a184c64d060b7105c131c852e094c9'
for tag,step in [('01',10),('02',5)]:
 d=pathlib.Path('sparse-'+tag+'-frames');d.mkdir(exist_ok=True);times=list(range(0,50,step));
 for i,s in enumerate(times):subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-threads','2','-ss',str(s),'-i',str(src),'-an','-frames:v','1','-vf','scale=320:320:flags=lanczos',str(d/f'{i:03}.png')],check=True)
 subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-threads','2','-framerate',f'1/{step}','-i',str(d/'%03d.png'),'-an','-c:v','libx264','-preset','fast','-crf','14','-pix_fmt','yuv420p','-video_track_timescale','1000','-movflags','+faststart','sparse-'+tag+'.mp4'],check=True)
 probe=subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=duration,nb_frames,r_frame_rate,avg_frame_rate:frame=pts_time','-of','json','sparse-'+tag+'.mp4']);out=json.loads(probe);assert [float(f['pts_time']) for f in out['frames']]==times;json.dump({'source_sample_seconds':times,'encoded_probe':out,'resize':'320x320 Lanczos, silent H264'},open('sparse-'+tag+'-schedule.json','w'),indent=2)
