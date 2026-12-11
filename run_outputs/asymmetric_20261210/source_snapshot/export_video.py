"""Render saved growth rounds to a labeled MP4 without rerunning the experiment."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import numpy as np
from PIL import Image

from .saved_results import ResultSet, visible_node_count
from .viewer import ComparisonViewer, METHOD_LABELS, METHODS


def find_ffmpeg(explicit=None):
    if explicit:
        return str(explicit)
    installed = shutil.which('ffmpeg')
    if installed:
        return installed
    bundled = list((Path(__file__).resolve().parents[2]/'.build_deps/imageio_ffmpeg/binaries').glob('ffmpeg*.exe'))
    if bundled:
        return str(bundled[0])
    raise FileNotFoundError('FFmpeg is required for MP4 export. Supply --ffmpeg with its executable path.')


def export_video(results, scene, seed, output, *, fps=30, rounds_per_second=6, ffmpeg=None,
                 foliage=True, leaf_density=5, smooth=False, studio=False, focus='All'):
    import polyscope as ps
    import polyscope.imgui as gui

    encoder = find_ffmpeg(ffmpeg)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(f'Choose a new filename: {output}')
    viewer = ComparisonViewer(ps, gui, results, scene, seed)
    viewer.presentation = True
    viewer.studio = studio
    viewer.focus = focus
    viewer.foliage = foliage
    viewer.leaf_density = leaf_density
    viewer.layers['Target crown'] = True
    viewer.layers['Redirected branches'] = True
    viewer.initialize()
    ps.set_window_size(1600, 900)
    viewer.reset_view(panel_height=210 if smooth else 190)
    shown = list(METHODS) if focus == 'All' else [focus]

    def labels():
        width, _ = ps.get_window_size()
        flags = gui.ImGuiWindowFlags_
        gui.SetNextWindowPos((30, 15), gui.ImGuiCond_.ImGuiCond_Always)
        gui.SetNextWindowSize((width-60, 0), gui.ImGuiCond_.ImGuiCond_Always)
        gui.Begin('Recorded growth', flags=flags.ImGuiWindowFlags_NoDecoration|flags.ImGuiWindowFlags_AlwaysAutoResize)
        position = viewer.round+viewer.phase
        gui.TextUnformatted(f'CONSTRAINED TREE GROWTH | {scene} / seed {seed} | round {position:.1f} / {viewer.saved.max_round}')
        gui.TextUnformatted('Synchronized growth rounds | identical inputs and view | gold: accepted redirection | orange: collision')
        gui.Separator()
        if gui.BeginTable('Recorded methods', len(shown), flags=gui.ImGuiTableFlags_.ImGuiTableFlags_SizingStretchSame):
            for method, label in zip(METHODS, METHOD_LABELS):
                if method not in shown:
                    continue
                gui.TableNextColumn()
                tree = viewer.saved.trees[method]
                count = visible_node_count(viewer.saved.seed_node_count, tree.batches, viewer.round)-viewer.saved.seed_node_count
                status = 'finished' if viewer.round >= len(tree.batches) else 'growing'
                gui.TextUnformatted(f'{method} | {label}')
                gui.TextUnformatted(f'NOW: {count} new branches | {status}')
                gui.TextUnformatted(f"FINAL: coverage {float(tree.stats['coverage']):.2%} | hits {tree.stats['intersecting_new_edges']} | {float(tree.stats['generation_ms']):.2f} ms")
            gui.EndTable()
        gui.TextUnformatted(f'Data: {results.directory.name} | coverage radius {results.coverage_distance:.2f} | decorative wood and leaves; metrics use skeletons')
        if smooth:
            gui.TextUnformatted('Smooth display interpolation between stored rounds | NOW counts completed branches; FINAL metrics are unchanged')
        gui.End()

    ps.set_user_callback(labels)
    viewer.set_round(0)
    ps.frame_tick()
    width, height = ps.get_buffer_size()
    process = subprocess.Popen([encoder, '-v', 'error', '-f', 'rawvideo', '-pixel_format', 'rgb24',
        '-video_size', f'{width}x{height}', '-framerate', str(fps), '-i', '-', '-an',
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p',
        '-movflags', '+faststart', '-n', str(output)], stdin=subprocess.PIPE, stderr=subprocess.PIPE,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    frame_count = 0
    records = []
    try:
        steps = max(1,round(fps/rounds_per_second)) if smooth else 1
        positions = np.arange(viewer.saved.max_round*steps+1)/steps
        for position in positions:
            round_ = int(position)
            viewer.set_position(position) if smooth else viewer.set_round(round_)
            ps.frame_tick()
            pixels = ps.screenshot_to_buffer(transparent_bg=False, include_UI=True)
            rgb = np.ascontiguousarray(pixels[:, :, :3])
            repeats = fps*2 if position == 0 else (fps*3 if position == viewer.saved.max_round else (1 if smooth else max(1, round(fps/rounds_per_second))))
            start = frame_count
            for _ in range(repeats):
                process.stdin.write(rgb.tobytes())
                frame_count += 1
            records.append(dict(round=round_, first_frame=start, frames=repeats,
                display_position=float(position),
                decorative_leaves=viewer.leaf_counts.copy(),
                visible_nodes={m: visible_node_count(viewer.saved.seed_node_count,t.batches,round_) for m,t in viewer.saved.trees.items()}))
            if position in (0, viewer.saved.max_round//2, viewer.saved.max_round):
                Image.fromarray(pixels).save(output.with_name(f'{output.stem}_round{round_}.png'))
        process.stdin.close()
        error = process.stderr.read().decode('utf-8', errors='replace')
        if process.wait():
            raise RuntimeError(error)
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
    decode = subprocess.run([encoder, '-v', 'error', '-i', str(output), '-f', 'null', '-'],
                            capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    if decode.returncode:
        raise RuntimeError(decode.stderr.decode('utf-8', errors='replace'))
    source = results.directory/'skeletons'/f'{scene}_seed{seed}.npz'
    metadata = dict(scene=scene, seed=seed, source_results=results.directory.name,
                    skeleton_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                    runs_csv_sha256=hashlib.sha256((results.directory/'runs.csv').read_bytes()).hexdigest(),
                    resolution=[width,height], fps=fps, frames=frame_count, duration_seconds=frame_count/fps,
                    decode_passed=True, geometry_regenerated=False, display_radius_only=True,
                    decorative_foliage=foliage, leaf_density=leaf_density,
                    studio_shading=studio, shown_methods=shown,
                    smooth_interpolation=smooth, transition_steps=steps,
                    interpolation_rule='smoothstep branch growth; delayed leaf expansion; retiring leaves shrink' if smooth else None,
                    foliage_source='current visible twig geometry; no evaluation points',
                    foliage_wall_filter='omit leaf and petiole when their combined AABB touches any wall',
                    frame_schedule=records)
    output.with_suffix('.json').write_text(json.dumps(metadata, indent=2)+'\n', encoding='utf-8')
    print(f'Exported {output}: {frame_count} frames, {frame_count/fps:.2f}s, decode passed', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--scene', default='narrow')
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--ffmpeg', type=Path)
    parser.add_argument('--no-leaves', action='store_true')
    parser.add_argument('--leaf-density', type=int, choices=(3,5,7), default=5)
    parser.add_argument('--smooth', action='store_true',help='Interpolate display geometry between exact stored rounds')
    parser.add_argument('--studio',action='store_true')
    parser.add_argument('--focus',choices=('All',*METHODS),default='All')
    parser.add_argument('--rounds-per-second',type=float,default=6.)
    args = parser.parse_args()
    export_video(ResultSet(args.results), args.scene, args.seed, args.output, ffmpeg=args.ffmpeg,
                 foliage=not args.no_leaves, leaf_density=args.leaf_density,
                 smooth=args.smooth, rounds_per_second=args.rounds_per_second,
                 studio=args.studio,focus=args.focus)


if __name__ == '__main__':
    main()
