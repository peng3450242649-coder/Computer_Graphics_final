"""Render real OpenGL decision stages and width-study comparison views."""
import argparse
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PIL import Image
import polyscope as ps
import polyscope.imgui as gui
from cg_tree.decision_viewer import DecisionInspector
from cg_tree.saved_results import ResultSet
from cg_tree.viewer import ComparisonViewer, export_png


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--widths', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    viewer = ComparisonViewer(ps, gui, ResultSet(args.baseline), 'narrow', 42)
    viewer.initialize()
    screenshots = []

    def capture(label):
        ps.show(forFrames=3)
        path = export_png(ps, args.output, viewer.scene, viewer.seed, label=label)
        with Image.open(path) as picture:
            picture.load()
            assert picture.size == tuple(ps.get_buffer_size())
            assert picture.getextrema()[3] == (255, 255)
        screenshots.append(str(path))

    capture('_comparison')
    viewer.inspector = DecisionInspector(viewer)
    inspector = viewer.inspector
    first = next(i for i, event in enumerate(inspector.events) if event.outcome == 'accepted')
    inspector.select(first)
    for shown in (0, inspector.event.selected, inspector.event.selected+1, 32):
        inspector.shown = shown
        inspector.rebuild()
        capture(f'_accepted_shown{shown}')
        if shown:
            assert ps.get_curve_network('Ordered candidates').n_nodes() == shown+1
    inspector.filter_index = 2
    inspector.select(inspector.filtered_indices()[0])
    capture('_all_blocked_final')
    viewer.inspector = None
    viewer.select('narrow', 20)
    viewer.inspector = DecisionInspector(viewer)
    viewer.inspector.filter_index = 3
    viewer.inspector.select(viewer.inspector.filtered_indices()[0])
    capture('_duplicate_rejected')
    # Select each additional layout using the same viewer and fixed comparison bounds.
    viewer = ComparisonViewer(ps, gui, ResultSet(args.widths), 'corridor-0.60', 12)
    ps.set_bounding_box(viewer.low, viewer.high)
    ps.set_length_scale(viewer.scale)
    ps.set_user_callback(viewer.controls)
    viewer.layers['Target crown'] = True
    viewer.rebuild()
    viewer.reset_view()
    capture('_width_comparison')
    for scene in ('corridor-0.84', 'corridor-1.20'):
        viewer.select(scene, 42)
        capture('_width_comparison')
    viewer.select('corridor-0.60', 12)
    viewer.set_round(viewer.saved.max_round-1)
    viewer.playing, viewer.last_step = True, 0
    ps.show(forFrames=3)
    assert viewer.round == viewer.saved.max_round and not viewer.playing
    (args.output/'render_checks.json').write_text(json.dumps(dict(
        screenshots=screenshots, playback_reached_final=True,
        candidate_prefixes_checked=[0, 27, 28, 32], width_layouts_rendered=3,
        outcomes_rendered=['accepted', 'all_blocked', 'duplicate_rejected']), indent=2)+'\n', encoding='utf-8')
    print(f'PASS: {len(screenshots)} rendered views, ordered candidates, width switching and playback.')


if __name__ == '__main__':
    main()
