"""Move and rotate walls in 3D, then grow all three policies on the new layout."""

import argparse
from dataclasses import replace
from itertools import product

import numpy as np

from .custom_scene import Layout, Wall, generate, walls_from_preset
from .presentation_geometry import BOX_FACES
from .scenes import DEFAULT_SEED, make_scene
from .wall_transforms import (ZERO, angles_from_matrix, corridor, pivot, rotated, rotation_matrix,
                              set_gap, translated)
from .viewer import BOX_EDGES, ComparisonViewer, crown_wireframe

ACCENT = (.42, .90, .79, 1.)
MUTED = (.70, .79, .84, 1.)
WARNING = (1., .78, .37, 1.)
ERROR = (1., .48, .39, 1.)
CAMERAS = {"Oblique": (.65, -1., .56), "Front": (0., -1., .001), "Top": (0., -.001, 1.)}


def xyz(values):
    return tuple(round(float(v), 3) for v in values)


class WallEditor:
    def __init__(self, ps, gui, seed=DEFAULT_SEED):
        self.ps, self.gui = ps, gui
        self.trunk = make_scene()
        self.layout = Layout(walls_from_preset("narrow"), seed)
        self.selected = 0
        self.homes = list(self.layout.walls)
        self.linked = {0, 1}
        self.mode = 'Group'
        self.rotate = False
        self.camera = "Oblique"
        self.generated = self.results = self.viewer = None
        self.pending = False
        self.error = ""
        self.handles = []
        self.window_size = None
        self.wall_click = False

    def initialize(self):
        ps = self.ps
        ps.set_program_name("Garden trees | Wall Studio 3D")
        ps.set_use_prefs_file(False)
        ps.init()
        ps.set_window_size(1440, 900)
        ps.set_build_default_gui_panels(False)
        ps.set_open_imgui_window_for_user_callback(False)
        ps.set_automatically_compute_scene_extents(False)
        ps.set_up_dir("z_up")
        ps.set_ui_scale(1.)
        ps.set_SSAA_factor(2)
        self.gizmo = ps.add_transformation_gizmo("Wall transform")
        self.gizmo.set_allow_translation(True)
        self.gizmo.set_allow_rotation(False)
        self.gizmo.set_allow_scaling(False)
        self.gizmo.set_allow_nonuniform_scaling(False)
        self.edit()
        ps.set_user_callback(self.controls)

    def edit(self):
        self.viewer = None
        self.ps.set_ground_plane_mode("none")
        self.ps.set_transparency_mode("pretty")
        self.ps.set_background_color((.94, .96, .96))
        self.preview()
        self.fit()

    def preview(self):
        """Draw only the common trunk and draft geometry, never a stale tree."""
        self.wall_click = False
        ps = self.ps
        ps.remove_all_structures()
        base = self.trunk
        grid = []
        for a in np.arange(-2.5, 2.51, .5):
            grid.extend([(a, -2.5, 0.), (a, 2.5, 0.), (-2.5, a, 0.), (2.5, a, 0.)])
        lines = ps.register_curve_network("Ground grid", np.array(grid),
                                          np.arange(len(grid)).reshape(-1, 2), color=(.70, .77, .77))
        lines.set_radius(.005, relative=False)
        points, edges = crown_wireframe(np.array(base.crown_center), np.array(base.crown_radii))
        crown = ps.register_curve_network("Target crown", points, edges, color=(.25, .55, .41))
        crown.set_radius(.011, relative=False)
        edges = np.column_stack((base.seed_parents[1:], np.arange(1, len(base.seed_nodes))))
        trunk = ps.register_curve_network("Seed trunk", base.seed_nodes, edges, color=(.55, .28, .09))
        trunk.set_radius(.045, relative=False)
        self.handles = []
        for i, wall in enumerate(self.layout.walls, 1):
            corners = wall.corners()
            frame = ps.register_curve_network(f"Outline {i}", corners, BOX_EDGES)
            panel = ps.register_surface_mesh(f"Wall {i}", corners, BOX_FACES)
            self.handles.append((frame, panel))
        self.select(self.selected)

    @property
    def indices(self):
        return (self.selected, *sorted(self.linked - {self.selected}))

    def select(self, index):
        old = self.selected
        self.selected = index
        if not self.layout.walls:
            self.linked = set()
        elif self.mode == "Single":
            self.linked = {index}
        elif self.mode == "Symmetric" and index not in self.linked:
            self.linked = {index, old}
        else:
            self.linked.add(index)
        self.place_gizmo()
        self.highlight()

    def set_mode(self, mode):
        self.mode = mode
        if mode == "Single":
            self.linked = {self.selected}
        elif mode == "Group":
            self.linked = set(range(len(self.layout.walls)))
        elif len(self.linked) != 2:
            self.linked = {self.selected, (self.selected + 1) % len(self.layout.walls)}
        self.select(self.selected)

    def anchor(self):
        if self.mode == "Group" or self.rotate:
            return pivot(self.layout.walls, self.indices)
        return np.asarray(self.layout.walls[self.selected].center)

    def place_gizmo(self):
        g = self.gizmo
        g.set_enabled(bool(self.layout.walls))
        if not self.layout.walls:
            return
        g.set_allow_translation(not self.rotate)
        g.set_allow_rotation(self.rotate)
        g.set_gizmo_scale(1.25 if self.rotate else 1.)
        transform = np.eye(4)
        transform[:3, 3] = self.anchor()
        if self.rotate:
            transform[:3, :3] = rotation_matrix(self.layout.walls[self.selected].angles)
        g.set_transform(transform)
        self.last_transform = g.get_transform().copy()

    def highlight(self):
        self.hits = self.layout.conflicts(self.trunk)
        for i, (frame, panel) in enumerate(self.handles):
            active = i in self.linked
            color = (.02, .51, .51) if active else (.41, .51, .61)
            if i + 1 in self.hits:
                color = (.90, .20, .12)
            frame.set_color(color)
            frame.set_radius(.018 if active else .009, relative=False)
            panel.set_color(color)
            panel.set_transparency(.28 if active else .14)

    def set_walls(self, walls, index=0, *, homes=None):
        self.layout = replace(self.layout, walls=tuple(walls))
        self.homes = list(walls) if homes is None else homes
        self.selected = index
        self.mode = "Group" if homes is None and len(walls) > 1 else "Single"
        self.linked = set(range(len(walls))) if self.mode == "Group" else {index}
        self.rotate = False
        self.error = ""
        self.preview()

    def add_wall(self):
        walls = self.layout.walls
        y = 1.
        while any(w.center == (0., y, 2.) for w in walls):
            y = round(y + .25, 3)
        wall = Wall((0., y, 2.), (2., .15, 4.))
        self.set_walls((*walls, wall), len(walls), homes=[*self.homes, wall])

    def delete_wall(self):
        walls = list(self.layout.walls)
        del walls[self.selected]
        del self.homes[self.selected]
        self.set_walls(walls, max(0, min(self.selected, len(walls) - 1)), homes=self.homes)

    def apply(self, walls, *, dragging=False):
        previous = self.layout.walls
        if walls == previous:
            return
        self.layout = replace(self.layout, walls=tuple(walls))
        self.error = ""
        for i, wall in enumerate(walls):
            if wall != previous[i]:
                frame, panel = self.handles[i]
                corners = wall.corners()
                frame.update_node_positions(corners)
                panel.update_vertex_positions(corners)
        if not dragging:
            self.place_gizmo()
        self.highlight()
        self.ps.request_redraw()

    def move_to(self, position, dragging=False):
        walls = self.layout.walls
        origin = pivot(walls, self.indices) if self.mode == "Group" else walls[self.selected].center
        delta = np.subtract(position, origin)
        self.apply(translated(walls, self.indices, delta, self.mode == "Symmetric"), dragging=dragging)

    def turn_to(self, angles, dragging=False):
        walls = self.layout.walls
        old = rotation_matrix(walls[self.selected].angles)
        delta = rotation_matrix(angles) @ old.T
        updated = list(rotated(walls, self.indices, delta))
        # Keep the exact Euler representation entered by the user, including at +/-90 degrees.
        updated[self.selected] = replace(updated[self.selected], angles=angles)
        self.apply(tuple(updated), dragging=dragging)

    def reset(self, position, rotation):
        walls = list(self.layout.walls)
        for i in self.indices:
            w = walls[i]
            walls[i] = replace(w, center=self.homes[i].center if position else w.center,
                               angles=ZERO if rotation else w.angles)
        self.apply(tuple(walls))

    def pick_wall(self):
        """Select on release so camera and gizmo drags keep their original target."""
        g = self.gui
        io = g.GetIO()
        if self.mode != "Single" or not self.handles or io.WantCaptureMouse:
            self.wall_click = False
            return
        if g.IsMouseClicked(0):
            self.wall_click = True
        if not self.wall_click:
            return
        if io.MouseDragMaxDistanceSqr[0] > 16:
            self.wall_click = False
        elif g.IsMouseReleased(0):
            self.wall_click = False
            x, y = g.GetMousePos()
            width, height = self.ps.get_window_size()
            # Thin crown/grid lines and the seed trunk may lie over a wall.
            for dx, dy in ((0, 0), (3, 0), (-3, 0), (0, 3), (0, -3), (6, 0), (-6, 0)):
                if not (0 <= x + dx < width and 0 <= y + dy < height):
                    continue
                hit = self.ps.pick(screen_coords=(x + dx, y + dy))
                if not hit.is_hit and dx == dy == 0:
                    return
                for i, (frame, panel) in enumerate(self.handles):
                    if hit.structure_name in (frame.get_name(), panel.get_name()):
                        if i != self.selected:
                            self.select(i)
                            self.ps.request_redraw()
                        return

    def sync_drag(self):
        if not self.layout.walls:
            return
        transform = self.gizmo.get_transform()
        if np.array_equal(transform, self.last_transform):
            return
        self.wall_click = False
        self.last_transform = transform.copy()
        if self.rotate:
            self.turn_to(angles_from_matrix(transform[:3, :3]), dragging=True)
        else:
            self.move_to(xyz(transform[:3, 3]), dragging=True)

    def fit(self):
        """Keep the editor beside the model. Do not move the camera during a drag."""
        ps = self.ps
        w, h = ps.get_window_size()
        self.window_size = (w, h)
        self.dock = min(372, max(290, w - 340))
        corners = np.array(list(product((-2.5, 2.5), (-2.5, 2.5), (0., 5.5))))
        points = np.vstack([corners, *(wall.corners() for wall in self.layout.walls)])
        lo, hi = points.min(axis=0), points.max(axis=0)
        scale = float(np.linalg.norm(hi - lo))
        ps.set_bounding_box(lo, hi)
        ps.set_length_scale(scale)
        back = np.array(CAMERAS[self.camera])
        back /= np.linalg.norm(back)
        right = np.cross((0, 0, 1), back)
        right /= np.linalg.norm(right)
        up = np.cross(back, right)
        half = .57 * max(np.ptp(points @ up), np.ptp(points @ right) * h / max(1, w-self.dock-30))
        center = (lo + hi) / 2 - right * half * (self.dock+16) / max(h, 1)
        ps.set_view_projection_mode("orthographic")
        ps.look_at(center + scale * back, center)
        ps.set_vertical_fov_degrees(float(np.degrees(2 * np.arctan(half / (2 * scale)))))

    def build(self):
        self.pending = False
        try:
            results = generate(self.layout)
        except (ValueError, OSError) as exc:
            self.error = str(exc)
            return
        self.results, self.generated = results, self.layout
        self.compare()

    def compare(self):
        if self.layout != self.generated:
            raise ValueError("Generate this layout first.")
        self.gizmo.set_enabled(False)
        self.viewer = v = ComparisonViewer(self.ps, self.gui, self.results, "custom", self.layout.seed)
        self.ps.set_bounding_box(v.low, v.high)
        self.ps.set_length_scale(v.scale)
        self.ps.set_background_color((.96, .97, .96))
        v.layers["Redirected branches"] = True
        v.set_view_preset(self.camera)

    def result_controls(self):
        v, g = self.viewer, self.gui
        inspecting = v.inspector is not None
        v.controls()
        if inspecting or v.inspector is not None or not v.panel_visible:
            return
        # ImGui appends to the same window on a second Begin within this frame.
        # This keeps the controls above the trees without editing ComparisonViewer.
        g.Begin("Garden comparison")
        g.Separator()
        back = g.Button("Edit walls")
        g.SameLine(spacing=16)
        g.TextColored(ACCENT, f"GENERATED   /   {len(self.layout.walls)} walls   /   seed {self.layout.seed}")
        g.End()
        if back:
            self.edit()

    def choice(self, label, active):
        g = self.gui
        g.PushStyleColor(g.ImGuiCol_Button, (.02, .45, .42, 1.) if active else (.20, .27, .32, 1.))
        clicked = g.Button(label)
        g.PopStyleColor()
        return clicked

    def vector_field(self, key, label, values):
        g = self.gui
        g.TextUnformatted(label)
        width = (g.GetContentRegionAvail()[0] - 16) / 3
        result = list(values)
        for axis, name in enumerate("XYZ"):
            if axis:
                g.SameLine(spacing=8)
            g.SetNextItemWidth(width)
            options = dict(v_min=.001, v_max=100., flags=g.ImGuiSliderFlags_AlwaysClamp) if key == "size" else {}
            step, fmt = (.5, "%.2f") if key == "angles" else (.01, "%.3f")
            changed, value = g.DragFloat(f"##{key}{name}", values[axis], step,
                                         format=name + "  " + fmt, **options)
            if changed:
                result[axis] = round(float(value), 3)
        return tuple(result) if tuple(result) != tuple(values) else None

    def fields(self):
        g = self.gui
        walls = self.layout.walls
        if not walls:
            g.TextWrapped("Open space. Add a wall to start editing.")
            return
        g.SetNextItemWidth(145.)
        labels = [f"Wall {i+1} / {len(walls)}" for i in range(len(walls))]
        changed, index = g.Combo("##active", self.selected, labels)
        if changed:
            self.select(index)
        g.SameLine()
        if g.Button("Delete active"):
            self.delete_wall()
            return

        for i, mode in enumerate(("Single", "Group", "Symmetric")):
            if i:
                g.SameLine()
            g.BeginDisabled(i > 0 and len(walls) < 2)
            if self.choice(mode, self.mode == mode):
                self.set_mode(mode)
            g.EndDisabled()
        if self.mode == "Single":
            g.TextColored(ACCENT, "Click a wall in 3D to select it.")
        else:
            g.TextColored(MUTED, "Linked")
            for i in range(len(walls)):
                if i % 6 != 0 or i == 0:
                    g.SameLine()
                g.BeginDisabled(i == self.selected)
                if self.choice(str(i + 1), i in self.linked):
                    if self.mode == "Symmetric":
                        self.linked = {self.selected, i}
                    else:
                        self.linked ^= {i}
                    self.select(self.selected)
                g.EndDisabled()

        g.Separator()
        if self.choice("Move", not self.rotate):
            self.rotate = False
            self.place_gizmo()
        g.SameLine()
        if self.choice("Rotate", self.rotate):
            self.rotate = True
            self.place_gizmo()
        g.SameLine()
        g.TextColored(MUTED, f"{len(self.indices)} selected")
        g.TextColored(MUTED, "Drag in 3D or Ctrl + click a number.")
        w = walls[self.selected]
        group = self.mode == "Group"
        center = pivot(walls, self.indices) if group else w.center
        position = self.vector_field("center", "Group center" if group else "Active wall center", center)
        if position is not None:
            self.move_to(position)
        angles = self.vector_field("angles", "Active rotation (degrees)  /  XYZ", w.angles)
        if angles is not None:
            self.turn_to(angles)
        size = self.vector_field("size", "Active size  /  local XYZ", w.size)
        if size is not None:
            changed = list(self.layout.walls)
            changed[self.selected] = replace(changed[self.selected], size=size)
            self.apply(tuple(changed))
        if g.Button("Reset move"):
            self.reset(True, False)
        g.SameLine()
        if g.Button("Reset angles"):
            self.reset(False, True)
        g.SameLine()
        if g.Button("Reset both"):
            self.reset(True, True)

        if self.mode != "Single" and len(self.indices) == 2:
            g.Separator()
            pair = corridor(self.layout.walls, self.indices)
            if pair is None:
                g.TextColored(WARNING, "Width requires parallel wall faces.")
            else:
                width = float(pair[1])
                g.TextColored(WARNING if width < 0 else ACCENT, f"Clear width   {width:.3f}" +
                              ("   /   overlap" if width < 0 else ""))
                g.SetNextItemWidth(-1.)
                changed, value = g.SliderFloat("##gap", max(0., width), 0., max(3., width), "%.3f",
                                                g.ImGuiSliderFlags_AlwaysClamp)
                if changed:
                    self.apply(set_gap(self.layout.walls, self.indices, round(value, 3)))
                for i, value in enumerate((.60, .84, 1.20)):
                    if i:
                        g.SameLine()
                    if g.Button(f"{value:.2f}", ((self.dock - 48) / 3, 0)):
                        self.apply(set_gap(self.layout.walls, self.indices, value))

    def editor_controls(self):
        g = self.gui
        self.sync_drag()
        self.pick_wall()
        size = self.ps.get_window_size()
        if size != self.window_size:
            self.fit()
        g.SetNextWindowPos((14., 14.), g.ImGuiCond_Always)
        g.SetNextWindowSize((self.dock, max(180, size[1]-28)), g.ImGuiCond_Always)
        g.PushStyleColor(g.ImGuiCol_WindowBg, (.075, .13, .16, .98))
        g.PushStyleVar(g.ImGuiStyleVar_WindowPadding, (16., 16.))
        g.PushStyleVar(g.ImGuiStyleVar_FramePadding, (6., 4.))
        flags = g.ImGuiWindowFlags_NoTitleBar | g.ImGuiWindowFlags_NoMove | g.ImGuiWindowFlags_NoResize
        g.Begin("Custom walls", flags=flags)
        g.TextColored(ACCENT, "GARDEN TREES    /    WALL STUDIO 3D")
        g.Spacing()
        g.TextUnformatted("Layout")
        for i, (name, preset) in enumerate((("Open", "open"), ("One wall", "one-wall"), ("Corridor", "narrow"))):
            if i:
                g.SameLine(spacing=8)
            if g.Button(name, ((self.dock - 48) / 3, 0)):
                self.set_walls(walls_from_preset(preset))
                self.fit()
        g.Spacing()
        g.SetNextItemWidth(116.)
        changed, seed = g.InputInt("Random seed", self.layout.seed)
        if changed:
            self.layout = replace(self.layout, seed=seed)
            self.error = ""
        g.SameLine()
        if g.Button("+ Add wall"):
            self.add_wall()
        g.Separator()
        self.fields()
        g.Spacing()
        g.Separator()
        g.Spacing()
        g.SetNextItemWidth(142.)
        cameras = tuple(CAMERAS)
        changed, index = g.Combo("##camera", cameras.index(self.camera), cameras)
        g.SameLine()
        if g.Button("Fit view") or changed:
            self.camera = cameras[index]
            self.fit()
        g.Spacing()
        g.Separator()
        g.Spacing()
        current = self.generated == self.layout
        problem = ""
        if self.layout.seed < 0:
            problem = "Enter a non-negative seed."
        elif self.hits:
            problem = "Wall(s) " + ", ".join(map(str, self.hits)) + " touch the seed trunk. Move or resize."
        if problem or self.error:
            g.TextColored(ERROR, "CHECK LAYOUT" if problem else "GENERATION FAILED")
            g.TextWrapped(problem or self.error)
        elif current:
            g.TextColored(ACCENT, "GENERATED   /   Layout up to date")
        else:
            g.TextColored(WARNING, "DRAFT   /   Not generated")
        g.Spacing()
        g.BeginDisabled(bool(problem))
        g.PushStyleColor(g.ImGuiCol_Button, (.03, .43, .39, 1.))
        run = g.Button("Generate   M0  +  M1  +  M2", (-1., 38.))
        g.PopStyleColor()
        g.EndDisabled()
        if run:
            g.TextColored(ACCENT, "Growing three trees ...")
        show = current and g.Button("View current results", (-1., 0.))
        g.End()
        g.PopStyleVar(2)
        g.PopStyleColor()
        if run:
            self.pending = True
            self.ps.request_redraw()
        elif show:
            self.compare()

    def controls(self):
        if self.viewer is not None:
            self.result_controls()
        elif self.pending:
            self.build()
            self.ps.request_redraw()
        else:
            self.editor_controls()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    if not 0 <= args.seed <= 2**31 - 1:
        parser.error("Use a seed between 0 and 2147483647.")
    import polyscope as ps
    import polyscope.imgui as gui
    editor = WallEditor(ps, gui, args.seed)
    editor.initialize()
    ps.show()


if __name__ == "__main__":
    main()
