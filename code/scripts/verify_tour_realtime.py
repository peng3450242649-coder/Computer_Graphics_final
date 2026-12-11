"""Run one complete tour using its real callback and default frame pacing."""
import json
from pathlib import Path
import sys
from time import perf_counter, sleep
import polyscope as ps
import polyscope.imgui as gui

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.demo_tour import DemoTour
from cg_tree.saved_results import ResultSet

tour=DemoTour(ps,gui,ResultSet(ROOT/'run_outputs/final_20261209'),ResultSet(ROOT/'run_outputs/width_study_20261209'))
start=perf_counter()
transitions=[]
previous=-1
while not tour.paused and perf_counter()-start<70:
    ps.frame_tick()
    if tour.stage!=previous:
        transitions.append(dict(stage=tour.stage+1,wall_seconds=perf_counter()-start,tour_seconds=tour.seconds))
        previous=tour.stage
        print(f'Real-time tour: stage {tour.stage+1}/6',flush=True)
    sleep(.005)
assert tour.paused and tour.seconds==60.
assert [t['stage'] for t in transitions]==[1,2,3,4,5,6]
report=dict(default_frame_pacing=True,no_user_input=True,finished_at_seconds=tour.seconds,
            wall_elapsed_seconds=perf_counter()-start,transitions=transitions)
(ROOT/'run_outputs/tour_20261210/realtime_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report))
