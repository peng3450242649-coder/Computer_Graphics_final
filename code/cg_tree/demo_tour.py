"""A 60-second guided tour of verified saved experiments."""
import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from .decision_viewer import DecisionInspector
from .saved_results import ResultSet
from .viewer import ComparisonViewer, METHOD_LABELS

ROOT = Path(__file__).resolve().parents[2]
STARTS = (0., 8., 18., 28., 36., 52.)
DURATION = 60.
TITLES = ('Identical inputs, identical open-space trees',
          'Walls expose the difference between growth policies',
          'M2 searches 32 directions in a fixed order',
          'Local redirection can also fail',
          'Synchronized growth in a tighter corridor',
          'Early stagnation and a conditional coverage gain')
CAPTIONS = (
    'No obstacles: M0, M1 and M2 produce exactly the same skeleton.',
    'Orange: M0 intersects walls. M1 rejects collisions. Gold: M2 accepts a redirected branch.',
    'Red candidates are blocked; green are feasible. Gold marks the first feasible candidate.',
    'All 32 candidates hit a wall. This proposal is rejected; M2 cannot always find a way around.',
    'Same seed and growth rounds for all methods. Leaves and interpolated frames are display only.',
    'This selected case illustrates stagnation. Across all seeds, gains depend on layout and evaluation distance.',
)


class DemoTour:
    def __init__(self, ps, gui, main_results, width_results):
        self.ps, self.gui = ps, gui
        self.main_results, self.width_results = main_results, width_results
        self.viewer = ComparisonViewer(ps,gui,main_results,'narrow',42)
        self.viewer.panel_visible = False
        self.viewer.initialize()
        # Replay once before starting the clock; check topology exactly and coordinates to display tolerance.
        self.inspector = DecisionInspector(self.viewer)
        self.accepted = next(i for i,e in enumerate(self.inspector.events) if e.outcome=='accepted')
        self.blocked = next(i for i,e in enumerate(self.inspector.events) if e.outcome=='all_blocked')
        self.seconds, self.stage, self.paused = 0., -1, False
        self._window_size = None
        self.seek(0.)
        self.last_tick = perf_counter()
        ps.set_user_callback(self.controls)
        ps.request_redraw()

    def enter(self, stage):
        self.stage = stage
        v,ps = self.viewer,self.ps
        v.inspector = None
        v.playing = v.spinning = False
        v.focus = 'All'
        v.studio = False
        v.presentation = stage in (0,4,5)
        v.foliage = True
        v.leaf_density = 5
        v.layers = {label:label=='Walls' for label in v.layers}
        v.layers['Redirected branches'] = stage in (1,4,5)
        if stage < 4:
            v.results = self.main_results
            v.select('open' if stage==0 else 'narrow',42)
        else:
            v.results = self.width_results
            v.select('corridor-0.60',12)
        ps.set_bounding_box(v.low,v.high)
        ps.set_length_scale(v.scale)
        v.set_view_preset('Oblique')
        if stage in (2,3):
            self.inspector.select(self.accepted if stage==2 else self.blocked)
            self.inspector.shown = 0
            self.inspector.rebuild()
        elif stage==5:
            v.layers['Remaining points'] = True
            v.rebuild()
        self.reset_view()

    def reset_view(self):
        if self.stage in (2,3):
            self.inspector.reset_view()
        else:
            self.viewer.reset_view(reserve_ui=True,panel_height=225)

    def seek(self, seconds):
        self.seconds = float(np.clip(seconds,0.,DURATION))
        stage = min(len(STARTS)-1,int(np.searchsorted(STARTS,self.seconds,side='right')-1))
        if stage != self.stage:
            self.enter(stage)
        elapsed = self.seconds-STARTS[stage]
        if stage in (2,3):
            # Leave time to see the original direction, then scan, then hold all candidates.
            scan_seconds = 6. if stage==2 else 4.
            shown = int(np.clip((elapsed-1.)/scan_seconds*32,0,32))
            if shown != self.inspector.shown:
                self.inspector.shown = shown
                self.inspector.rebuild()
        elif stage==4:
            fraction = float(np.clip((elapsed-1.)/13.,0,1))
            position = fraction*self.viewer.saved.max_round
            if position != self.viewer.round+self.viewer.phase:
                self.viewer.set_position(position)
        if self.seconds==DURATION:
            self.paused = True

    def explore(self):
        v = self.viewer
        v.inspector = None
        v.panel_visible = True
        self.ps.set_bounding_box(v.low,v.high)
        self.ps.set_length_scale(v.scale)
        v.rebuild()
        v.reset_view()
        v._last_frame = perf_counter()
        self.ps.set_user_callback(v.controls)

    def labels(self, interactive=True):
        gui,ps,v = self.gui,self.ps,self.viewer
        width,_ = ps.get_window_size()
        flags = gui.ImGuiWindowFlags_
        gui.SetNextWindowPos((width/2,12),gui.ImGuiCond_.ImGuiCond_Always,(.5,0))
        gui.SetNextWindowSize((width-32,0),gui.ImGuiCond_.ImGuiCond_Always)
        gui.Begin('Guided tour',flags=flags.ImGuiWindowFlags_NoDecoration|flags.ImGuiWindowFlags_AlwaysAutoResize)
        gui.TextUnformatted(f'GARDEN TREES | {self.stage+1}/6 | {self.seconds:04.1f} / 60 s | {TITLES[self.stage]}')
        gui.TextWrapped(CAPTIONS[self.stage])
        gui.Separator()
        if self.stage in (2,3):
            event = self.inspector.event
            selected = 'none' if event.selected is None else f'#{event.selected+1}'
            gui.TextUnformatted(f'narrow / seed 42 | event #{self.inspector.index+1} | round {event.round} | parent {event.parent}')
            gui.TextUnformatted(f'Shown: {self.inspector.shown}/32 | first feasible: {selected} | outcome: {event.outcome}')
            gui.TextWrapped('Candidates after the first feasible one are explanatory only. Duplicate endpoints are checked after selection.')
        else:
            gui.TextUnformatted(f'{v.scene} / seed {v.seed} | displayed round {v.round+v.phase:.1f} / {v.saved.max_round} | FINAL metrics below')
            if gui.BeginTable('Tour methods',3,flags=gui.ImGuiTableFlags_.ImGuiTableFlags_SizingStretchSame):
                for method,label in zip(('M0','M1','M2'),METHOD_LABELS):
                    gui.TableNextColumn()
                    tree = v.saved.trees[method]
                    gui.TextUnformatted(f'{method} | {label}')
                    gui.TextUnformatted(f"Coverage {float(tree.stats['coverage']):.2%} | hits {tree.stats['intersecting_new_edges']}")
                    reason = 'no new branches' if tree.stats['termination']=='no_segments_added' else 'round limit'
                    gui.TextUnformatted(f'Stop: round {len(tree.batches)} | {reason}')
                gui.EndTable()
        gui.TextWrapped(f'Source: {v.results.directory.name} | coverage radius 0.30 | centerline geometry; decorative leaves do not enter metrics')
        if interactive:
            if gui.Button('Resume [Space]' if self.paused else 'Pause [Space]'):
                self.paused = not self.paused
                if not self.paused and self.seconds==DURATION: self.seek(0.)
            gui.SameLine()
            if gui.Button('Previous'): self.seek(STARTS[max(0,self.stage-1)])
            gui.SameLine()
            if gui.Button('Next'): self.seek(STARTS[self.stage+1] if self.stage<5 else DURATION)
            gui.SameLine()
            if gui.Button('Replay'):
                self.seek(0.)
                self.paused = False
            gui.SameLine()
            free_view = gui.Button('Explore freely')
        else:
            free_view = False
        gui.End()
        if free_view: self.explore()

    def controls(self):
        now = perf_counter()
        elapsed = now-self.last_tick
        self.last_tick = now
        if self.gui.IsKeyPressed(self.gui.ImGuiKey.ImGuiKey_Space,False):
            self.paused = not self.paused
            if not self.paused and self.seconds==DURATION: self.seek(0.)
        if not self.paused: self.seek(self.seconds+elapsed)
        if not self.paused: self.ps.request_redraw()
        size = self.ps.get_buffer_size()
        if size != self._window_size:
            self.reset_view()
            self._window_size = size
        self.labels()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results',type=Path,default=ROOT/'run_outputs/final_20261209')
    parser.add_argument('--width-results',type=Path,default=ROOT/'run_outputs/width_study_20261209')
    args=parser.parse_args()
    import polyscope as ps
    import polyscope.imgui as gui
    DemoTour(ps,gui,ResultSet(args.results),ResultSet(args.width_results))
    ps.show()


if __name__=='__main__':
    main()
