"""Export the same deterministic guided tour as a 60-second MP4."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
import polyscope as ps
import polyscope.imgui as gui

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.demo_tour import DemoTour, STARTS, TITLES
from cg_tree.saved_results import ResultSet, visible_node_count
from cg_tree.export_video import find_ffmpeg


def main():
    out=ROOT/'deliverables/tour_20261210/guided_demo.mp4'
    if out.exists(): raise FileExistsError(out)
    out.parent.mkdir(exist_ok=True)
    tour=DemoTour(ps,gui,ResultSet(ROOT/'run_outputs/final_20261209'),ResultSet(ROOT/'run_outputs/width_study_20261209'))
    ps.set_frame_tick_limit_fps_mode('ignore_limits')
    tour.paused=True
    ps.set_window_size(1600,900)
    ps.set_user_callback(lambda:tour.labels(interactive=False))
    tour.reset_view()
    ps.frame_tick()
    width,height=ps.get_buffer_size()
    encoder=find_ffmpeg()
    process=subprocess.Popen([encoder,'-v','error','-f','rawvideo','-pixel_format','rgb24',
        '-video_size',f'{width}x{height}','-framerate','30','-i','-','-an','-c:v','libx264',
        '-preset','medium','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart','-n',str(out)],
        stdin=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    records=[]
    try:
        for frame in range(1800):
            tour.seek(frame/30)
            ps.frame_tick()
            pixels=ps.screenshot_to_buffer(transparent_bg=False,include_UI=True)
            process.stdin.write(np.ascontiguousarray(pixels[:,:,:3]).tobytes())
            v=tour.viewer
            records.append(dict(frame=frame,seconds=frame/30,stage=tour.stage+1,scene=v.scene,seed=v.seed,
                round=v.round+v.phase,
                completed_nodes={m:visible_node_count(v.saved.seed_node_count,t.batches,v.round) for m,t in v.saved.trees.items()},
                candidates=tour.inspector.shown if tour.stage in (2,3) else None))
            if frame%300==0: print(f'Video: {frame}/1800 frames',flush=True)
    finally:
        process.stdin.close()
        errors=process.stderr.read().decode('utf-8',errors='replace')
        status=process.wait()
    if status: raise RuntimeError(errors)
    subprocess.run([encoder,'-v','error','-i',str(out),'-f','null','-'],check=True,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    source_paths=[ROOT/'run_outputs/final_20261209'/p for p in ('protocol.json','runs.csv','skeletons/open_seed42.npz','skeletons/narrow_seed42.npz')]
    source_paths += [ROOT/'run_outputs/width_study_20261209'/p for p in ('protocol.json','runs.csv','skeletons/corridor-0.60_seed12.npz')]
    meta=dict(fps=30,frames=1800,duration_seconds=60,resolution=[width,height],full_decode_passed=True,
        stage_starts=STARTS,stage_titles=TITLES,frames_data=records,
        sources_sha256={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in source_paths},
        mp4_sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    out.with_suffix('.json').write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    print(f'Exported and decoded: {out}',flush=True)


if __name__=='__main__': main()
