"""Independently check tour video timing, stored states and source hashes."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.export_video import find_ffmpeg
from cg_tree.decisions import capture_decisions


def main():
    out=ROOT/'deliverables/tour_20261210'
    meta=json.loads((out/'guided_demo.json').read_text())
    for relative,sha in meta['sources_sha256'].items():
        assert hashlib.sha256((ROOT/relative).read_bytes()).hexdigest()==sha
    assert hashlib.sha256((out/'guided_demo.mp4').read_bytes()).hexdigest()==meta['mp4_sha256']
    assert meta['fps']==30 and meta['frames']==1800 and meta['duration_seconds']==60
    assert meta['resolution']==[1600,900]
    records=meta['frames_data']
    assert len(records)==1800
    _,events,_=capture_decisions(ROOT/'run_outputs/final_20261209','narrow',42)
    selected=[next(e for e in events if e.outcome==outcome) for outcome in ('accepted','all_blocked')]
    assert selected[0].selected==27 and selected[0].round==6 and selected[1].round==8
    sources={}
    counts=[0]*6
    node_checks=0
    for i,frame in enumerate(records):
        seconds=i/30
        stage=int(np.searchsorted([0,8,18,28,36,52],seconds,side='right'))
        assert frame['frame']==i and frame['seconds']==seconds and frame['stage']==stage
        counts[stage-1]+=1
        scene,seed=('open',42) if stage==1 else (('narrow',42) if stage<5 else ('corridor-0.60',12))
        assert (frame['scene'],frame['seed'])==(scene,seed)
        key=(scene,seed)
        if key not in sources:
            folder='width_study_20261209' if stage>=5 else 'final_20261209'
            with np.load(ROOT/'run_outputs'/folder/'skeletons'/f'{scene}_seed{seed}.npz') as arrays:
                sources[key]={k:arrays[k] for k in arrays.files}
        data=sources[key]
        final=max(len(data[f'{m}_batches']) for m in ('M0','M1','M2'))
        position=float(np.clip((seconds-37)/13,0,1))*final if stage==5 else float(final)
        assert abs(frame['round']-position)<1e-12
        for method in ('M0','M1','M2'):
            expected=len(data['seed_nodes'])+int(data[f'{method}_batches'][:int(position)].sum())
            assert frame['completed_nodes'][method]==expected
            node_checks+=1
        if stage in (3,4):
            start,scan=(18,6) if stage==3 else (28,4)
            assert frame['candidates']==int(np.clip((seconds-start-1)/scan*32,0,32))
        else:
            assert frame['candidates'] is None
    encoder=find_ffmpeg()
    decode=subprocess.run([encoder,'-v','info','-nostats','-progress','pipe:1','-i',str(out/'guided_demo.mp4'),'-f','null','-'],
        capture_output=True,text=True,encoding='utf-8',check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    actual_frames=int(re.findall(r'^frame=(\d+)',decode.stdout,re.M)[-1])
    assert actual_frames==1800 and '1600x900' in decode.stderr and '30 fps' in decode.stderr and 'Video: h264' in decode.stderr
    review=out/'video_review'
    review.mkdir(exist_ok=True)
    for stage,seconds in enumerate((3,12,26,34,44,58),1):
        subprocess.run([encoder,'-v','error','-ss',str(seconds),'-i',str(out/'guided_demo.mp4'),'-frames:v','1',
            '-update','1','-y',str(review/f'stage{stage}.png')],check=True,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    report=dict(frames_verified=1800,completed_node_checks=node_checks,stage_frame_counts=counts,
        source_files_verified=len(meta['sources_sha256']),full_decode_frame_count=actual_frames,
        codec='h264',resolution=[1600,900],fps=30,seconds=60,
        decision_panels=[dict(round=e.round,parent=e.parent,first_feasible=e.selected+1 if e.selected is not None else None,
                              outcome=e.outcome) for e in selected],
        metadata_note='round and completed_nodes describe the comparison owner state; decision panels show the event round and its pre-round local geometry instead.',
        extracted_review_frames=6)
    (ROOT/'run_outputs/tour_20261210/media_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__': main()
