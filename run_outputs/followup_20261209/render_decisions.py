import sys
from pathlib import Path
sys.path.insert(0,str(Path('code').resolve()))
import polyscope as ps
import polyscope.imgui as gui
from cg_tree.saved_results import ResultSet
from cg_tree.viewer import ComparisonViewer,export_png
from cg_tree.decision_viewer import DecisionInspector
results=ResultSet(Path('run_outputs/final_20261209'))
v=ComparisonViewer(ps,gui,results,'narrow',42)
v.initialize()
v.inspector=DecisionInspector(v)
for index,label in [(0,'accepted'),(4,'all_blocked')]:
 v.inspector.select(index)
 ps.show(forFrames=3)
 print(export_png(ps,Path('run_outputs/followup_20261209/screenshots'),'narrow',42,label='_'+label),flush=True)
