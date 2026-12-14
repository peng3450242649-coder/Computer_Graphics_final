"""Exercise guided-tour states in real OpenGL and save review images."""
import argparse
import json
from pathlib import Path
import sys
import time
import numpy as np
from PIL import Image
import polyscope as ps
import polyscope.imgui as gui

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.demo_tour import DemoTour, STARTS
from cg_tree.output_paths import new_output
from cg_tree.saved_results import ResultSet
from cg_tree.decisions import verify_decisions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    out = new_output(parser, args.output, "demo_check")
    tour=DemoTour(ps,gui,ResultSet(ROOT/'run_outputs/final_20261209'),ResultSet(ROOT/'run_outputs/width_study_20261209'))
    ps.set_frame_tick_limit_fps_mode('ignore_limits')
    tour.paused=True
    ps.set_user_callback(lambda:tour.labels())
    checks=[]
    for seconds in (0.,7.99,8.,17.99,18.,22.,27.99,28.,32.,35.99,36.,42.,51.99,52.,60.):
        tour.seek(seconds)
        ps.frame_tick()
        ps.frame_tick()
        expected=min(5,np.searchsorted(STARTS,seconds,side='right')-1)
        assert tour.stage==expected
        if expected in (2,3):
            assert tour.inspector.event.outcome==('accepted' if expected==2 else 'all_blocked')
        checks.append(dict(seconds=seconds,stage=tour.stage,scene=tour.viewer.scene,seed=tour.viewer.seed,
            round=tour.viewer.round+tour.viewer.phase,candidates=tour.inspector.shown if expected in (2,3) else None))
        if seconds in (0.,8.,27.99,35.99,42.,60.):
            Image.fromarray(ps.screenshot_to_buffer(transparent_bg=False,include_UI=True)).save(out/f'stage{expected+1}.png')
    assert tour.paused
    tour.seek(22.)
    assert tour.stage==2
    tour.seek(0.)
    assert tour.viewer.scene=='open' and tour.viewer.results==tour.main_results
    ps.set_user_callback(tour.controls)
    tour.paused=True
    ps.frame_tick()
    held=tour.seconds
    ps.frame_tick()
    assert tour.seconds==held
    tour.paused=False
    tour.last_tick=time.perf_counter()-.5
    ps.request_redraw()
    ps.frame_tick()
    assert tour.seconds>=.5, tour.seconds
    tour.paused=True
    ps.set_window_size(1024,768)
    ps.frame_tick()
    ps.frame_tick()
    Image.fromarray(ps.screenshot_to_buffer(transparent_bg=False,include_UI=True)).save(out/'small_window.png')
    tour.seek(22.)
    tour.explore()
    ps.frame_tick()
    ps.frame_tick()
    assert tour.viewer.inspector is None and tour.viewer.panel_visible
    Image.fromarray(ps.screenshot_to_buffer(transparent_bg=False,include_UI=True)).save(out/'explore_from_decision.png')
    viewer=tour.viewer
    viewer.layers['Coverage difference']=True
    viewer.set_round(viewer.saved.max_round)
    raw=viewer.masks()
    viewer.check_walls=True
    viewer.rebuild()
    clear=viewer.masks()
    assert all(not (c & ~r).any() for c,r in zip(clear,raw))
    assert sum(r.sum() for r in raw)>sum(c.sum() for c in clear)
    ps.frame_tick()
    ps.frame_tick()
    Image.fromarray(ps.screenshot_to_buffer(transparent_bg=False,include_UI=True)).save(out/'overlay.png')
    inspect=tour.inspector
    verify_decisions(inspect.result,inspect.events,inspect.obstacles,tour.main_results.protocol['growth_parameters']['step_length'])
    report=dict(states=checks,occlusion_overlay_verified=True,pause_resume_verified=True,replay_and_backward_seek_verified=True,
        end_holds=True,small_window_rendered=True,exit_decision_to_free_view_verified=True,
        decision_events_verified=len(inspect.events),accepted_event=inspect.events[tour.accepted].round,
        accepted_candidate=inspect.events[tour.accepted].selected+1)
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__': main()
