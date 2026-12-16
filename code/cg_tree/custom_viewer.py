"""Edit axis-aligned walls in 3D, then grow all three policies on the new layout."""

import argparse
from dataclasses import replace
from itertools import product

import numpy as np

from .custom_scene import Layout, Wall, generate, walls_from_preset
from .presentation_geometry import BOX_FACES
from .scenes import DEFAULT_SEED, make_scene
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
        self.camera = "Oblique"
        self.generated = self.results = self.viewer = None
        self.pending = False
        self.error = ""
        self.handles = []
        self.window_size = None

    def initialize(self):
        ps = self.ps
        ps.set_program_name("Garden trees | Custom walls")
        ps.set_use_prefs_file(False)
        ps.init()
        ps.set_window_size(1440, 900)
        ps.set_build_default_gui_panels(False)
        ps.set_open_imgui_window_for_user_callback(False)
        ps.set_automatically_compute_scene_extents(False)
        ps.set_up_dir("z_up")
        ps.set_ui_scale(1.)
        ps.set_SSAA_factor(2)
        self.gizmo = ps.add_transformation_gizmo("Move selected wall")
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

    def select(self, index):
        self.selected = index
        self.gizmo.set_enabled(bool(self.layout.walls))
        if self.layout.walls:
            self.gizmo.set_position(self.layout.walls[index].center)
        self.highlight()

    def highlight(self):
        self.hits = self.layout.conflicts(self.trunk)
        for i, (frame, panel) in enumerate(self.handles):
            active = i == self.selected
            color = (.02, .51, .51) if active else (.41, .51, .61)
            if i + 1 in self.hits:
                color = (.90, .20, .12)
            frame.set_color(color)
            frame.set_radius(.018 if active else .009, relative=False)
            panel.set_color(color)
            panel.set_transparency(.28 if active else .14)

    def set_walls(self, walls, index=0):
        self.layout = replace(self.layout, walls=tuple(walls))
        self.selected = index
        self.error = ""
        self.preview()

    def add_wall(self):
        walls = self.layout.walls
        # Find a distinct starting position. Existing walls are never moved.
        y = 1.
        while any(w.center == (0., y, 2.) for w in walls):
            y = round(y + .25, 3)
        self.set_walls((*walls, Wall((0., y, 2.), (2., .15, 4.))), len(walls))

    def delete_wall(self):
        walls = list(self.layout.walls)
        del walls[self.selected]
        self.set_walls(walls, max(0, min(self.selected, len(walls) - 1)))

    def update_wall(self, wall, *, dragging=False):
        walls = list(self.layout.walls)
        if wall == walls[self.selected]:
            return
        walls[self.selected] = wall
        self.layout = replace(self.layout, walls=tuple(walls))
        self.error = ""
        frame, panel = self.handles[self.selected]
        corners = wall.corners()
        frame.update_node_positions(corners)
        panel.update_vertex_positions(corners)
        if not dragging:
            self.gizmo.set_position(wall.center)
        self.highlight()
        self.ps.request_redraw()

    def sync_drag(self):
        if self.layout.walls:
            center = xyz(self.gizmo.get_position())
            wall = self.layout.walls[self.selected]
            if center != wall.center:
                self.update_wall(replace(wall, center=center), dragging=True)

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

    def fields(self):
        g = self.gui
        walls = self.layout.walls
        if not walls:
            g.TextWrapped("Open space. Add a wall to start editing.")
            return
        g.SetNextItemWidth(-1.)
        labels = [f"Wall {i+1}   /   {len(walls)}" for i in range(len(walls))]
        changed, index = g.Combo("##selected-wall", self.selected, labels)
        if changed:
            self.select(index)
        wall = walls[self.selected]
        for key, label in (("center", "Center"), ("size", "Full size")):
            g.Spacing()
            g.TextUnformatted(label)
            values = list(getattr(wall, key))
            width = (g.GetContentRegionAvail()[0] - 16) / 3
            for axis, name in enumerate("XYZ"):
                if axis:
                    g.SameLine(spacing=8)
                g.SetNextItemWidth(width)
                options = dict(v_min=.001, v_max=100., flags=g.ImGuiSliderFlags_AlwaysClamp) if key == "size" else {}
                changed, value = g.DragFloat(f"##{key}{name}", values[axis], .01,
                                               format=name + "  %.3f", **options)
                if changed:
                    values[axis] = value
                    wall = replace(wall, **{key: xyz(values)})
                    self.update_wall(wall)
        g.Spacing()
        g.TextColored(MUTED, "Drag arrows in 3D or drag a number.")
        g.TextColored(MUTED, "Ctrl + click a number to type.")
        g.Spacing()
        g.TextColored(MUTED, "Collision bounds     X        Y        Z")
        for label, values in (("Min", wall.box.lower), ("Max", wall.box.upper)):
            g.TextUnformatted(label + "    " + "     ".join(f"{v: .4f}" for v in values))

    def editor_controls(self):
        g = self.gui
        self.sync_drag()
        size = self.ps.get_window_size()
        if size != self.window_size:
            self.fit()
        g.SetNextWindowPos((14., 14.), g.ImGuiCond_Always)
        g.SetNextWindowSize((self.dock, max(180, size[1]-28)), g.ImGuiCond_Always)
        g.PushStyleColor(g.ImGuiCol_WindowBg, (.075, .13, .16, .98))
        g.PushStyleVar(g.ImGuiStyleVar_WindowPadding, (16., 16.))
        g.PushStyleVar(g.ImGuiStyleVar_FramePadding, (6., 6.))
        flags = g.ImGuiWindowFlags_NoTitleBar | g.ImGuiWindowFlags_NoMove | g.ImGuiWindowFlags_NoResize
        g.Begin("Custom walls", flags=flags)
        g.TextColored(ACCENT, "GARDEN TREES    /    WALL EDITOR")
        g.Spacing()
        g.TextUnformatted("Layout")
        for i, (name, preset) in enumerate((("Open", "open"), ("One wall", "one-wall"), ("Corridor", "narrow"))):
            if i:
                g.SameLine(spacing=8)
            if g.Button(name, ((self.dock - 48) / 3, 0)):
                self.set_walls(walls_from_preset(preset))
                self.fit()
        g.Spacing()
        g.SetNextItemWidth(150.)
        changed, seed = g.InputInt("Random seed", self.layout.seed)
        if changed:
            self.layout = replace(self.layout, seed=seed)
            self.error = ""
        g.Spacing()
        g.Separator()
        g.Spacing()
        if g.Button("+ Add wall"):
            self.add_wall()
        g.SameLine()
        g.BeginDisabled(not self.layout.walls)
        if g.Button("Delete selected"):
            self.delete_wall()
        g.EndDisabled()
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
        g.TextColored(MUTED, "Green rings   Target crown")
        g.TextColored(MUTED, "Brown line    Fixed seed trunk")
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
