"""A local inspection view for actual recorded M2 decisions."""
from itertools import product
import numpy as np

from .collision import OBB, REDIRECTION_ANGLES_DEGREES, REDIRECTION_AZIMUTHS
from .decisions import capture_decisions

BLOCKED = (.86, .23, .25)
FREE = (.15, .64, .49)
SELECTED = (.98, .70, .14)
ORIGINAL = (.93, .38, .12)
BOX_EDGES = np.array(((0,1),(0,2),(0,4),(1,3),(1,5),(2,3),(2,6),(3,7),(4,5),(4,6),(5,7),(6,7)))
BOX_FACES = np.array(((0,1,3),(0,3,2),(4,6,7),(4,7,5),(0,4,5),(0,5,1),
                      (2,3,7),(2,7,6),(0,2,6),(0,6,4),(1,5,7),(1,7,3)))
FILTERS = ('All events', 'Accepted', 'All blocked', 'Duplicate rejected')
OUTCOMES = (None, 'accepted', 'all_blocked', 'duplicate_rejected')


class DecisionInspector:
    def __init__(self, owner):
        self.owner = owner
        self.ps, self.gui = owner.ps, owner.gui
        self.result, self.events, self.obstacles = capture_decisions(
            owner.results.directory, owner.scene, owner.seed, for_display=True
        )
        self.index, self.filter_index, self.shown = 0, 0, 32
        self.original_visible = True
        self.status = ''

    @property
    def event(self):
        return self.events[self.index]

    def filtered_indices(self):
        outcome = OUTCOMES[self.filter_index]
        return [i for i, event in enumerate(self.events) if outcome is None or event.outcome == outcome]

    def select(self, index):
        self.index = index
        self.shown = 32
        self.rebuild()
        self.reset_view()

    def reset_view(self):
        event = self.event
        heading = event.original_endpoint - event.start
        heading /= np.linalg.norm(heading)
        # Looking down a direction perpendicular to the original extension keeps it legible.
        up = np.array((0., 0., 1.))
        if abs(heading @ up) > .95:
            up = np.array((0., 1., 0.))
        back = np.cross(heading, up)
        back /= np.linalg.norm(back)
        back = back + .35 * up
        back /= np.linalg.norm(back)
        center = event.start + .07 * heading + .12 * up
        self.ps.set_view_projection_mode('orthographic')
        self.ps.look_at(center + 2. * back, center)
        self.ps.set_vertical_fov_degrees(float(np.degrees(2 * np.arctan(.80 / 4.))))

    def rebuild(self):
        ps, event = self.ps, self.event
        ps.remove_all_structures()
        ps.set_bounding_box(event.start - .5, event.start + .5)
        ps.set_length_scale(1.0)
        # Geometry available before this round, clipped only for presentation.
        seed_count = self.owner.saved.seed_node_count
        count = seed_count + int(self.result.batches[:event.round - 1].sum())
        edges = self.result.edges[self.result.edges[:, 1] < count]
        local = np.any(np.linalg.norm(self.result.nodes[edges] - event.start, axis=2) < .45, axis=1)
        if np.any(local):
            context = ps.register_curve_network('Existing branches', self.result.nodes[:count], edges[local], color=(.54,.58,.60))
            context.set_radius(.003, relative=False)
        for i, box in enumerate(self.obstacles):
            center = box.local(event.start) if isinstance(box, OBB) else event.start
            lo = np.maximum(box.lower, center - .45)
            hi = np.minimum(box.upper, center + .45)
            if np.all(lo < hi):
                corners = np.array(list(product(*zip(lo, hi))))
                if isinstance(box, OBB):
                    corners = box.world(corners)
                wall = ps.register_surface_mesh(f'Local wall patch {i}', corners, BOX_FACES, color=(.50,.56,.64))
                wall.set_transparency(.18)
                wire = ps.register_curve_network(f'Wall patch boundary {i}', corners, BOX_EDGES, color=(.52,.58,.63))
                wire.set_radius(.001, relative=False)
        points = np.vstack((event.start, event.candidates[:self.shown]))
        edges = np.column_stack((np.zeros(self.shown, dtype=int), np.arange(1, self.shown + 1)))
        if self.shown:
            rays = ps.register_curve_network('Ordered candidates', points, edges)
            rays.set_radius(.0017, relative=False)
            colors = np.array([BLOCKED if blocked else FREE for blocked in event.blocked[:self.shown]])
            rays.add_color_quantity('Collision feasibility', colors, defined_on='edges', enabled=True)
            marker = ps.register_point_cloud('Candidate endpoints', event.candidates[:self.shown])
            marker.set_radius(.004, relative=False)
            marker.add_color_quantity('Candidate feasibility', colors, enabled=True)
            current = ps.register_point_cloud('Current candidate', event.candidates[self.shown-1:self.shown], color=(.20,.38,.88))
            current.set_radius(.007, relative=False)
        if self.original_visible:
            original = ps.register_curve_network('Original blocked extension', np.array([event.start, event.original_endpoint]), np.array([[0,1]]), color=ORIGINAL)
            original.set_radius(.0035, relative=False)
        if event.selected is not None and self.shown > event.selected:
            chosen = ps.register_curve_network('First feasible candidate', np.array([event.start, event.candidates[event.selected]]), np.array([[0,1]]), color=SELECTED)
            chosen.set_radius(.0045, relative=False)
        origin = ps.register_point_cloud('Parent node', event.start[None, :], color=(.12,.17,.21))
        origin.set_radius(.009, relative=False)

    def controls(self):
        gui, ps = self.gui, self.ps
        event = self.event
        width, _ = ps.get_window_size()
        flags = gui.ImGuiWindowFlags_
        gui.SetNextWindowPos((width/2, 12), gui.ImGuiCond_.ImGuiCond_Always, (.5, 0))
        gui.SetNextWindowSize((min(width-24, 1120), 0), gui.ImGuiCond_.ImGuiCond_Always)
        gui.Begin('M2 decision', flags=flags.ImGuiWindowFlags_NoDecoration | flags.ImGuiWindowFlags_AlwaysAutoResize)
        gui.TextUnformatted(f'M2 DECISION LAB | {self.owner.scene} / seed {self.owner.seed} | replay checked against saved skeleton')
        back = gui.Button('Back to comparison')
        gui.SameLine()
        if gui.Button('Reset local view'):
            self.reset_view()
        gui.SameLine()
        capture = gui.Button('Export decision PNG')
        gui.SetNextItemWidth(170)
        changed, selected = gui.Combo('Outcome filter', self.filter_index, FILTERS)
        if changed:
            self.filter_index = selected
            indices = self.filtered_indices()
            if indices:
                self.select(indices[0])
        indices = self.filtered_indices()
        if indices:
            position = indices.index(self.index) if self.index in indices else 0
            gui.SameLine()
            if gui.Button('Previous event'):
                self.select(indices[max(0, position-1)])
            gui.SameLine()
            if gui.Button('Next event'):
                self.select(indices[min(len(indices)-1, position+1)])
            gui.SameLine()
            gui.SetNextItemWidth(180)
            changed, position = gui.SliderInt('Event in filter', indices.index(self.index)+1, 1, len(indices))
            if changed:
                self.select(indices[position-1])
        else:
            gui.TextUnformatted('No event of this outcome. The previous event remains visible.')
        event = self.event
        gui.Separator()
        gui.TextUnformatted(f'Event #{self.index+1} | round {event.round} | parent node {event.parent} | outcome: {event.outcome}')
        chosen = 'none' if event.selected is None else f'#{event.selected+1} (angle {REDIRECTION_ANGLES_DEGREES[event.selected//8]} deg, azimuth {(event.selected%8)*45} deg)'
        gui.TextUnformatted(f'First feasible: {chosen} | Accepted child: {event.child if event.child is not None else "none"}')
        gui.SetNextItemWidth(260)
        changed, shown = gui.SliderInt('Candidates shown in search order', self.shown, 0, 32)
        if changed:
            self.shown = shown
            self.rebuild()
        gui.SameLine()
        if gui.Button('Next candidate'):
            self.shown = min(32, self.shown+1)
            self.rebuild()
        gui.SameLine()
        if gui.Button('Show all'):
            self.shown = 32
            self.rebuild()
        gui.SameLine()
        changed, self.original_visible = gui.Checkbox('Original direction', self.original_visible)
        if changed:
            self.rebuild()
        if self.shown:
            k = self.shown-1
            condition = 'blocked' if event.blocked[k] else 'collision-free'
            gui.TextUnformatted(f'Blue marker: candidate #{k+1} | angle {REDIRECTION_ANGLES_DEGREES[k//REDIRECTION_AZIMUTHS]} deg | azimuth {(k%8)*45} deg | {condition}')
        gui.TextUnformatted('Red: blocked | Green: feasible | Gold: first feasible | Orange: original | Black: parent')
        gui.TextUnformatted('Later feasible candidates are diagnostic only. M2 chooses the first, then checks duplicate endpoints.')
        gui.TextUnformatted('Walls are locally cropped for display; collision tests use the complete boxes. This replay is untimed.')
        if self.status:
            gui.TextUnformatted(self.status)
        gui.End()
        if back:
            self.owner.inspector = None
            ps.set_bounding_box(self.owner.low, self.owner.high)
            ps.set_length_scale(self.owner.scale)
            self.owner.rebuild()
            self.owner.reset_view()
        elif capture:
            from .viewer import export_png
            path = export_png(ps, self.owner.results.directory/'screenshots', self.owner.scene, self.owner.seed,
                              label=f'_decision{self.index+1}_candidate{self.shown}')
            self.status = f'Saved {path.name}'
