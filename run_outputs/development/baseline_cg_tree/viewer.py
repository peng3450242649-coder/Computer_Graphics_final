"""Compare three saved tree skeletons in one interactive Polyscope view."""

import argparse
from dataclasses import dataclass
from itertools import count, product
from pathlib import Path
import sys
from zipfile import BadZipFile

import numpy as np
from PIL import Image

from .sca import METHODS, Indices, Points
from .scenes import DEFAULT_SEED, SCENE_OBSTACLES

METHOD_COLORS = ((0.22, 0.51, 0.70), (0.15, 0.56, 0.42), (0.55, 0.38, 0.70))
HIT_COLOR = (0.84, 0.30, 0.13)
WALL_COLOR = (0.51, 0.57, 0.62)
SCREENSHOTS_DIR = Path(__file__).resolve().parents[1] / "screenshots"
PNG_END_CHUNK = b"\x00\x00\x00\x00IEND\xae\x42\x60\x82"
BOX_EDGES = (
    (0, 1), (0, 2), (0, 4), (1, 3), (1, 5), (2, 3),
    (2, 6), (3, 7), (4, 5), (4, 6), (5, 7), (6, 7),
)
VIEW_BACK = np.array((0.45, -0.89, 0.32))
VIEW_BACK /= np.linalg.norm(VIEW_BACK)
VIEW_RIGHT = np.cross((0, 0, 1), VIEW_BACK)
VIEW_RIGHT /= np.linalg.norm(VIEW_RIGHT)
VIEW_UP = np.cross(VIEW_BACK, VIEW_RIGHT)


@dataclass(frozen=True)
class SavedScene:
    trees: list[tuple[Points, Indices, Indices]]
    walls: list[Points]
    seed_edge_count: int


def load_scene(path: Path, scene: str) -> SavedScene:
    obstacles = SCENE_OBSTACLES[scene]
    box_bounds = np.asarray([(box.lower, box.upper) for box in obstacles]).reshape(-1, 2, 3)
    walls = [np.asarray(list(product(*zip(box.lower, box.upper)))) for box in obstacles]
    with np.load(path, allow_pickle=False) as data:
        if not np.array_equal(data["obstacles"], box_bounds):
            raise ValueError("Saved obstacle bounds differ from the current scene definition.")
        trees = [
            (data[f"{method}_nodes"], data[f"{method}_edges"], data[f"{method}_intersecting_new_edges"])
            for method in METHODS
        ]
        return SavedScene(trees, walls, len(data["seed_nodes"]) - 1)


def export_png(ps, directory: Path, scene: str, seed: int) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    for number in count(1):
        suffix = "" if number == 1 else f"_{number}"
        path = directory / f"{scene}_seed{seed}{suffix}.png"
        try:
            path.touch(exist_ok=False)
        except FileExistsError:
            continue
        break

    try:
        # Let Python handle Unicode paths; Polyscope's native PNG writer can
        # silently fail for non-ASCII Windows paths.
        pixels = ps.screenshot_to_buffer(transparent_bg=False, include_UI=False)
        Image.fromarray(pixels).save(path, format="PNG")
        with path.open("rb") as image:
            image.seek(-len(PNG_END_CHUNK), 2)
            if image.read() != PNG_END_CHUNK:
                raise OSError("Polyscope did not finish writing the PNG.")
    except (OSError, RuntimeError):
        path.unlink(missing_ok=True)
        raise
    return path


def show_comparison(ps, gui, initial_scene: str, seed: int, scenes: dict[str, SavedScene]) -> None:
    scene_names = tuple(scenes)
    active_index = scene_names.index(initial_scene)
    export_status = ""
    # Share method placement and scene extents so switching preserves world-space zoom.
    points = np.vstack([
        array
        for saved in scenes.values()
        for array in [*(nodes for nodes, _, _ in saved.trees), *saved.walls]
    ])
    horizontal = points @ VIEW_RIGHT
    vertical = points @ VIEW_UP
    spacing = np.ptp(horizontal) + 0.8
    offset_bounds = spacing * np.abs(VIEW_RIGHT)
    low, high = points.min(axis=0) - offset_bounds, points.max(axis=0) + offset_bounds
    scene_scale = np.linalg.norm(high - low)

    ps.set_program_name(f"Tree skeleton comparison | seed {seed}")
    ps.set_use_prefs_file(False)
    ps.init()
    ps.set_window_size(1280, 720)
    ps.set_build_default_gui_panels(False)
    ps.set_open_imgui_window_for_user_callback(False)
    ps.set_ui_scale(1.2)
    ps.set_SSAA_factor(2)
    ps.set_up_dir("z_up")
    ps.set_ground_plane_mode("none")
    ps.set_background_color((0.96, 0.97, 0.96))
    ps.set_automatically_compute_scene_extents(False)
    ps.set_bounding_box(low, high)
    ps.set_length_scale(scene_scale)

    structures = {}
    for scene, saved in scenes.items():
        enabled = scene == initial_scene
        networks = []
        for index, (method, color, (nodes, edges, hits)) in enumerate(zip(METHODS, METHOD_COLORS, saved.trees)):
            offset = (index - 1) * spacing * VIEW_RIGHT
            tree = ps.register_curve_network(
                f"{scene} {method}", nodes + offset, edges, color=color, enabled=enabled
            )
            tree.set_radius(0.018, relative=False)
            if len(hits):
                colors = np.tile(color, (len(edges), 1))
                colors[np.isin(edges[:, 1], hits[:, 1])] = HIT_COLOR
                tree.add_color_quantity("Obstacle intersections", colors, defined_on="edges", enabled=True)
            networks.append(tree)
            for number, corners in enumerate(saved.walls, start=1):
                wall = ps.register_curve_network(
                    f"{scene} {method} wall {number}", corners + offset, BOX_EDGES,
                    color=WALL_COLOR, enabled=enabled,
                )
                wall.set_radius(0.012, relative=False)
                networks.append(wall)
        structures[scene] = networks

    def reset_view() -> None:
        ps.set_view_projection_mode("orthographic")
        depth = points @ VIEW_BACK
        center = (horizontal.min() + horizontal.max()) / 2 * VIEW_RIGHT
        center += (vertical.min() + vertical.max()) / 2 * VIEW_UP
        center += (depth.min() + depth.max()) / 2 * VIEW_BACK
        width, height = ps.get_buffer_size()
        aspect = width / height
        half_height = max(np.ptp(vertical), (np.ptp(horizontal) + 2 * spacing) / aspect) * 0.70
        center += 0.08 * half_height * VIEW_UP  # Leave room for the comparison toolbar.
        # Polyscope's orthographic half-height is 2 * scene scale * tan(fov / 2).
        fov = np.degrees(2 * np.arctan(half_height / (2 * scene_scale)))
        ps.look_at(center + scene_scale * VIEW_BACK, center)
        ps.set_vertical_fov_degrees(fov)

    def controls() -> None:
        nonlocal active_index, export_status
        width, _ = ps.get_window_size()
        flags = gui.ImGuiWindowFlags_
        gui.SetNextWindowPos((width / 2, 12), gui.ImGuiCond_.ImGuiCond_Always, (0.5, 0))
        gui.Begin("Comparison", flags=(
            flags.ImGuiWindowFlags_NoDecoration
            | flags.ImGuiWindowFlags_NoMove
            | flags.ImGuiWindowFlags_AlwaysAutoResize
        ))
        gui.SetNextItemWidth(145 * ps.get_ui_scale())
        changed, selected = gui.Combo("Scene", active_index, scene_names)
        if changed:
            for network in structures[scene_names[active_index]]:
                network.set_enabled(False)
            for network in structures[scene_names[selected]]:
                network.set_enabled(True)
            active_index = selected
        scene = scene_names[active_index]
        saved = scenes[scene]
        gui.SameLine(spacing=20)
        gui.TextUnformatted(f"seed {seed}")
        gui.SameLine(spacing=20)
        if gui.Button("Reset comparison view"):
            reset_view()
        if width >= 720:
            gui.SameLine(spacing=20)
        capture = gui.Button("Export PNG")
        if export_status:
            if width >= 1024:
                gui.SameLine(spacing=20)
            gui.TextUnformatted(export_status)
        for index, (method, color, (_, edges, hits)) in enumerate(zip(METHODS, METHOD_COLORS, saved.trees)):
            if index and width >= 900:
                gui.SameLine(spacing=20)
            label_color = tuple(0.35 + 0.65 * channel for channel in color)
            gui.TextColored((*label_color, 1.0), method)
            gui.SameLine()
            gui.TextUnformatted(f"{len(edges) - saved.seed_edge_count} new segments / {len(hits)} hits")
        if saved.walls:
            gui.TextUnformatted("Gray walls | Orange intersecting segments")
        gui.End()
        if capture:
            try:
                path = export_png(ps, SCREENSHOTS_DIR, scene, seed)
                export_status = f"Saved {path.name}"
                print(f"Saved screenshot to {path}")
            except (OSError, RuntimeError) as error:
                export_status = "Export failed. See terminal."
                print(f"Could not export screenshot: {error}", file=sys.stderr)

    reset_view()
    ps.set_user_callback(controls)
    ps.show()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", choices=tuple(SCENE_OBSTACLES), default="narrow", help="initial scene")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--results", type=Path, default=Path(__file__).resolve().parents[1] / "results")
    args = parser.parse_args()

    scenes = {}
    for scene in SCENE_OBSTACLES:
        path = args.results / "skeletons" / f"{scene}_seed{args.seed}.npz"
        try:
            scenes[scene] = load_scene(path, scene)
        except (OSError, KeyError, ValueError, BadZipFile) as error:
            if scene == args.scene:
                parser.error(f"Could not load {path}: {error}")

    try:
        import polyscope as ps
        import polyscope.imgui as gui
    except ImportError as error:
        parser.exit(1, f"Could not import Polyscope: {error}\n"
                       "Install it with: python -m pip install polyscope==2.6.1\n")
    show_comparison(ps, gui, args.scene, args.seed, scenes)


if __name__ == "__main__":
    main()
