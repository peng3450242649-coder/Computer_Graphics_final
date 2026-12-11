"""Fixed archived positions: separate display update time from frame_tick time."""
import argparse
import cProfile
import hashlib
import json
from pathlib import Path
import pstats
import sys
from time import perf_counter

import numpy as np
import polyscope as ps
import polyscope.imgui as gui
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.saved_results import ResultSet
from cg_tree.viewer import ComparisonViewer


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag',required=True)
    parser.add_argument('--studio',action='store_true')
    args=parser.parse_args()
    output=ROOT/'run_outputs/rendering_20261210'
    images=ROOT/'deliverables/rendering_20261210'
    results=ResultSet(ROOT/'run_outputs/final_20261209')
    viewer=ComparisonViewer(ps,gui,results,'narrow',42)
    viewer.presentation=True
    viewer.studio=args.studio
    viewer.panel_visible=False
    viewer.initialize()
    ps.set_user_callback(lambda:None)
    positions=[r+u for r in (8,16,24) for u in (.1,.3,.5,.8)]
    records=[]
    for focus in ('All','M2'):
        viewer.focus=focus
        viewer.rebuild()
        viewer.reset_view()
        for p in positions:
            viewer.set_position(p)
            ps.frame_tick()
        for repeat in range(2):
            for p in positions:
                start=perf_counter()
                viewer.set_position(p)
                updated=perf_counter()
                ps.frame_tick()
                end=perf_counter()
                records.append(dict(focus=focus,repeat=repeat,position=p,
                    update_ms=(updated-start)*1000,tick_ms=(end-updated)*1000,total_ms=(end-start)*1000,
                    update_kind=getattr(viewer,'last_update_kind','rebuild')))
        viewer.set_round(viewer.saved.max_round)
        ps.frame_tick()
        Image.fromarray(ps.screenshot_to_buffer(transparent_bg=False,include_UI=False)).save(images/f'{args.tag}_{focus}.png')
    profile=cProfile.Profile()
    profile.enable()
    for p in positions:
        viewer.set_position(p)
    profile.disable()
    with (output/f'{args.tag}_profile.txt').open('w',encoding='utf-8') as stream:
        pstats.Stats(profile,stream=stream).sort_stats('cumtime').print_stats(24)
    summary=[]
    for focus in ('All','M2'):
        rows=[r for r in records if r['focus']==focus]
        summary.append(dict(focus=focus,samples=len(rows),**{
            key:{'median':float(np.median([r[key] for r in rows])),
                 'p95':float(np.percentile([r[key] for r in rows],95)),
                 'mean':float(np.mean([r[key] for r in rows]))}
            for key in ('update_ms','tick_ms','total_ms')}))
    sources=[results.directory/'runs.csv',results.directory/'skeletons/narrow_seed42.npz']
    report=dict(tag=args.tag,scene='narrow',seed=42,resolution=list(ps.get_buffer_size()),
        ssaa=2,leaf_density=5,studio=args.studio,positions=positions,summary=summary,records=records,
        source_hashes={p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sources},
        note='Wall time through frame_tick return, including synchronization; not guaranteed steady interactive FPS.')
    (output/f'{args.tag}.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary))


if __name__=='__main__':
    main()
