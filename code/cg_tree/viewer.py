"""Explore paired tree skeletons, growth rounds and final canopy coverage."""
import argparse
from itertools import count, product
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
from PIL import Image
from .metrics import coverage_masks
from .saved_results import ResultSet, remaining_at_round, visible_node_count
from .sca import METHODS
from .scenes import DEFAULT_SEED
from .presentation_geometry import BOX_FACES, branch_mesh
from .foliage import leaf_mesh
from .growth_animation import GrowthTransition

METHOD_COLORS = ((.22, .51, .70), (.15, .56, .42), (.55, .38, .70))
METHOD_LABELS = ('Basic SCA', 'Collision rejection', 'Local redirection')
HIT_COLOR, REDIRECT_COLOR = (.90, .28, .10), (.92, .64, .14)
WALL_COLOR = (.51, .57, .62)
GAIN_COLOR, LOSS_COLOR = (.12, .67, .57), (.85, .27, .49)
BOX_EDGES = np.array(((0,1),(0,2),(0,4),(1,3),(1,5),(2,3),(2,6),(3,7),(4,5),(4,6),(5,7),(6,7)))
VIEW_BACK = np.array((.45, -.89, .32))
VIEW_BACK /= np.linalg.norm(VIEW_BACK)
VIEW_RIGHT = np.cross((0,0,1), VIEW_BACK)
VIEW_RIGHT /= np.linalg.norm(VIEW_RIGHT)
VIEW_UP = np.cross(VIEW_BACK, VIEW_RIGHT)


def crown_wireframe(center, radii):
    angle = np.linspace(0, 2*np.pi, 96, endpoint=False)
    rings = []
    for normal in range(3):
        ring = np.zeros((len(angle), 3))
        axes = [a for a in range(3) if a != normal]
        ring[:, axes[0]], ring[:, axes[1]] = np.cos(angle), np.sin(angle)
        rings.append(center + ring*radii)
    edges = np.concatenate([np.column_stack((np.arange(96), np.roll(np.arange(96),-1)))+96*k for k in range(3)])
    return np.vstack(rings), edges


def export_png(ps, directory, scene, seed, *, label='', include_ui=True):
    directory.mkdir(parents=True, exist_ok=True)
    for number in count(1):
        suffix = '' if number == 1 else f'_{number}'
        path = directory / f'{scene}_seed{seed}{label}{suffix}.png'
        try:
            path.touch(exist_ok=False)
        except FileExistsError:
            continue
        break
    try:
        # Python's image writer supports Chinese Windows paths.
        pixels = ps.screenshot_to_buffer(transparent_bg=False, include_UI=include_ui)
        Image.fromarray(pixels).save(path, format='PNG')
    except (OSError, RuntimeError):
        path.unlink(missing_ok=True)
        raise
    return path


class ComparisonViewer:
    def __init__(self, ps, gui, results, scene, seed):
        self.ps, self.gui, self.results = ps, gui, results
        self.scene, self.seed = scene, seed
        self.round = self.saved.max_round
        self.playing, self.speed, self.last_step = False, 3.0, perf_counter()
        self.layers = {'Walls': True, 'Target crown': False, 'Attraction points': False,
                       'Remaining points': False, 'Redirected branches': False, 'Coverage difference': False}
        self.include_ui, self.export_status, self.coverage_masks = True, '', None
        self.check_walls = False
        self.inspector = None
        self.presentation = False
        self.studio = False
        self.foliage = True
        self.leaf_density = 5
        self.leaf_counts = {}
        self.focus = 'All'
        self.smooth = True
        self.phase = 0.
        self.panel_visible = True
        self.spinning = False
        self.view_preset = 'Oblique'
        self.view_back,self.view_right,self.view_up = VIEW_BACK.copy(),VIEW_RIGHT.copy(),VIEW_UP.copy()
        self._transitions = {}
        self._transition_key = None
        self._last_frame = perf_counter()
        self._window_size = None
        self._frame_key = None
        self._dynamic_geometry = {}
        self.last_update_kind = 'rebuild'
        points = []
        for saved in results.saved.values():
            points.extend(t.nodes for t in saved.trees.values())
            if saved.angles is None:
                points.append(saved.obstacles.reshape(-1, 3))
            else:
                points.extend(box.corners() for box in saved.boxes)
            points.append(saved.crown_center + np.asarray(list(product((-1,1),repeat=3)))*saved.crown_radii)
        self.points = np.vstack(points)
        self.spacing = np.ptp(self.points @ VIEW_RIGHT) + 1.0
        offset_bounds = self.spacing * np.abs(VIEW_RIGHT)
        self.low, self.high = self.points.min(axis=0)-offset_bounds, self.points.max(axis=0)+offset_bounds
        self.scale = np.linalg.norm(self.high-self.low)

    @property
    def saved(self):
        return self.results.saved[self.scene, self.seed]

    def initialize(self):
        ps = self.ps
        ps.set_program_name('Garden trees | paired growth study')
        ps.set_use_prefs_file(False)
        ps.init()
        ps.set_window_size(1440, 900)
        ps.set_build_default_gui_panels(False)
        ps.set_open_imgui_window_for_user_callback(False)
        ps.set_ui_scale(1.0)
        ps.set_SSAA_factor(2)
        ps.set_up_dir('z_up')
        ps.set_ground_plane_mode('none')
        ps.set_background_color((.96,.97,.96))
        ps.set_automatically_compute_scene_extents(False)
        ps.set_bounding_box(self.low, self.high)
        ps.set_length_scale(self.scale)
        self.rebuild()
        self.reset_view()
        ps.set_user_callback(self.controls)

    def reset_view(self, reserve_ui=None, panel_height=None):
        if reserve_ui is None:
            reserve_ui = self.panel_visible
        points = self.points
        if self.presentation:
            base = np.asarray(list(product((-2.06,2.06),(-1.86,1.86),(-.15,0.))))
            points = np.vstack((points,base))
        horizontal, vertical, depth = (points @ basis for basis in (self.view_right,self.view_up,self.view_back))
        center = (horizontal.min()+horizontal.max())/2*self.view_right
        center += (vertical.min()+vertical.max())/2*self.view_up
        center += (depth.min()+depth.max())/2*self.view_back
        width, height = self.ps.get_buffer_size()
        spread = 2*self.spacing if self.focus == 'All' else 0
        if panel_height is None:
            panel_height = (410 if width >= 1200 else 500) if reserve_ui else 0
        visible_fraction = max(.2, (height-panel_height)/height)
        half_height = .57*max(np.ptp(vertical)/visible_fraction,
                              (np.ptp(horizontal)+spread)/(width/height))
        if reserve_ui:
            center += panel_height/height*half_height*self.view_up
        self.ps.set_view_projection_mode('orthographic')
        self.ps.look_at(center+self.scale*self.view_back, center)
        self._camera_target = center
        self.ps.set_vertical_fov_degrees(np.degrees(2*np.arctan(half_height/(2*self.scale))))

    def set_view_preset(self, preset):
        self.view_preset = preset
        self.spinning = False
        self.view_back = np.array({'Oblique':(.45,-.89,.32),'Front':(0.,-1.,.12),'Top':(.15,-.2,1.)}[preset])
        self.view_back /= np.linalg.norm(self.view_back)
        self.view_right = np.cross((0,0,1),self.view_back)
        self.view_right /= np.linalg.norm(self.view_right)
        self.view_up = np.cross(self.view_back,self.view_right)
        self.spacing = np.ptp(self.points @ self.view_right)+1.
        self.rebuild()
        self.reset_view()

    def toggle_panel(self):
        self.panel_visible = not self.panel_visible
        self.reset_view()

    def select(self, scene, seed):
        self.scene, self.seed = scene, seed
        self.round, self.playing = self.saved.max_round, False
        self.phase = 0.
        self._transitions.clear()
        self._transition_key = None
        self.coverage_masks, self.export_status = None, ''
        self.rebuild()

    def set_round(self, round_):
        self.round = max(0, min(round_, self.saved.max_round))
        self.phase = 0.
        if self.round < self.saved.max_round:
            self.layers['Coverage difference'] = False
        self.rebuild()

    def set_position(self, position):
        position = max(0.,min(float(position),self.saved.max_round))
        self.round = int(position)
        self.phase = position-self.round
        if position < self.saved.max_round:
            self.layers['Coverage difference'] = False
        if self.presentation and self.phase > 0 and self._frame_key == self.animation_key():
            self.update_animation_geometry()
        else:
            self.rebuild()

    def animation_key(self):
        # Topology changes at an integer round and when delayed leaves appear.
        return (self.round,self.phase>0,self.phase>.25)

    def update_animation_geometry(self):
        for method,handles in self._dynamic_geometry.items():
            frame = self._transitions[method].at(self.phase)
            offset = handles['offset']
            handles['network'].update_node_positions(frame.nodes+offset)
            vertices,_,_ = branch_mesh(frame.nodes,frame.edges,radii=frame.radii)
            handles['branches'].update_vertex_positions(vertices+offset)
            if self.foliage:
                self.leaf_counts[method] = frame.leaves.count
                if frame.leaves.count:
                    handles['leaves'].update_vertex_positions(frame.leaves.vertices+offset)
                    handles['stems'].update_node_positions(frame.leaves.stems.reshape(-1,3)+offset)
        self.last_update_kind = 'positions'

    def masks(self):
        if self.coverage_masks is None:
            s = self.saved
            boxes = s.boxes
            self.coverage_masks = tuple(coverage_masks(
                s.evaluation_points, s.trees[m].nodes, s.trees[m].edges,
                self.results.coverage_distance, boxes
            ) for m in ('M1', 'M2'))
        return tuple(pair[int(self.check_walls)] for pair in self.coverage_masks)

    def add_points(self, name, points, color, radius=.022):
        if len(points):
            cloud = self.ps.register_point_cloud(name, points, color=color)
            cloud.set_radius(radius, relative=False)

    def rebuild(self):
        ps, saved = self.ps, self.saved
        ps.remove_all_structures()
        studio = self.presentation and self.studio
        ps.set_transparency_mode('none' if studio else 'pretty')
        ps.set_ground_plane_mode('shadow_only' if studio else 'none')
        if studio:
            ps.set_ground_plane_height(-.026)
            ps.set_shadow_darkness(.22)
            ps.set_shadow_blur_iters(3)
        self._dynamic_geometry = {}
        self.last_update_kind = 'rebuild'
        self.leaf_counts = {}
        key = (self.scene,self.seed,self.round,self.leaf_density,self.foliage)
        if key != self._transition_key:
            self._transitions.clear()
            self._transition_key = key
        for index, (method, color) in enumerate(zip(METHODS,METHOD_COLORS)):
            if self.focus != 'All' and method != self.focus:
                continue
            tree = saved.trees[method]
            offset = (index-1)*self.spacing*self.view_right if self.focus == 'All' else np.zeros(3)
            n = visible_node_count(saved.seed_node_count,tree.batches,self.round)
            edges = tree.edges[tree.edges[:,1] < n]
            nodes,radii,animated_leaves = tree.nodes[:n],None,None
            if self.presentation and self.phase > 0:
                if method not in self._transitions:
                    self._transitions[method] = GrowthTransition(saved,tree,self.round,self.leaf_density,self.foliage)
                frame = self._transitions[method].at(self.phase)
                nodes,edges,radii,animated_leaves = frame.nodes,frame.edges,frame.radii,frame.leaves
            network = ps.register_curve_network(method,nodes+offset,edges,color=color)
            handles = {'network':network,'offset':offset}
            self._dynamic_geometry[method] = handles
            network.set_enabled(not self.presentation)
            network.set_radius(.018,relative=False)
            colors = np.tile(color,(len(edges),1))
            if self.layers['Redirected branches'] and tree.redirected_nodes is not None:
                colors[np.isin(edges[:,1],tree.redirected_nodes)] = REDIRECT_COLOR
            colors[np.isin(edges[:,1],tree.hits[:,1])] = HIT_COLOR
            network.add_color_quantity('Branch policy',colors,defined_on='edges',enabled=True)
            if self.presentation:
                vertices, faces, owners = branch_mesh(nodes, edges, radii=radii)
                mesh = ps.register_surface_mesh(f'{method} tapered branches', vertices+offset, faces, smooth_shade=True)
                handles['branches'] = mesh
                wood = np.tile((.34,.23,.14), (len(edges),1))
                if self.layers['Redirected branches'] and tree.redirected_nodes is not None:
                    wood[np.isin(edges[:,1],tree.redirected_nodes)] = REDIRECT_COLOR
                wood[np.isin(edges[:,1],tree.hits[:,1])] = HIT_COLOR
                mesh.add_color_quantity('Branch policy', wood[owners], defined_on='faces', enabled=True)
                if self.foliage:
                    leaves = animated_leaves if animated_leaves is not None else leaf_mesh(
                        nodes, edges, saved.seed_node_count,saved.obstacles, self.leaf_density, saved.angles)
                    self.leaf_counts[method] = leaves.count
                    if leaves.count:
                        surface = ps.register_surface_mesh(f'{method} leaves', leaves.vertices+offset,
                                                           leaves.faces, smooth_shade=False)
                        surface.add_color_quantity('Leaf tones', leaves.colors, defined_on='faces', enabled=True)
                        surface.set_material('wax' if studio else 'clay')
                        petioles = ps.register_curve_network(f'{method} leaf stems',
                            leaves.stems.reshape(-1,3)+offset, np.arange(2*leaves.count).reshape(-1,2),
                            color=(.31,.36,.15))
                        petioles.set_radius(.0025, relative=False)
                        handles.update(leaves=surface,stems=petioles)
                floor_nodes = np.array(((-2.,-1.8,-.035),(2.,-1.8,-.035),(2.,1.8,-.035),(-2.,1.8,-.035)))
                ps.register_surface_mesh(f'{method} garden floor', floor_nodes+offset,
                                         np.array(((0,1,2),(0,2,3))), color=(.80,.84,.72))
                curb = np.asarray(list(product((-2.06,2.06),(-1.86,1.86),(-.15,-.045))))
                ps.register_surface_mesh(f'{method} garden base', curb+offset, BOX_FACES, color=(.72,.72,.65))
                angle = np.arange(48)*2*np.pi/48
                soil = np.column_stack((.48*np.cos(angle),.48*np.sin(angle),np.full(48,-.030)))
                soil = np.vstack(((0,0,-.030),soil))
                soil_faces = np.column_stack((np.zeros(48,dtype=int),np.arange(48)+1,np.roll(np.arange(48),-1)+1))
                ps.register_surface_mesh(f'{method} planting bed',soil+offset,soil_faces,color=(.44,.36,.25))
            if self.layers['Walls']:
                for number, box in enumerate(saved.boxes):
                    corners = box.corners()
                    wall = ps.register_curve_network(f'{method} wall {number}',corners+offset,BOX_EDGES,color=WALL_COLOR)
                    wall.set_radius(.010,relative=False)
                    if self.presentation:
                        wall.set_radius(.005,relative=False)
                        if not studio:
                            surface = ps.register_surface_mesh(f'{method} wall surface {number}', corners+offset, BOX_FACES, color=(.57,.64,.68))
                            surface.set_transparency(.20)
            if self.layers['Target crown']:
                nodes,ring_edges = crown_wireframe(saved.crown_center,saved.crown_radii)
                crown = ps.register_curve_network(f'{method} target crown',nodes+offset,ring_edges,color=(.63,.69,.59))
                crown.set_radius(.007,relative=False)
            if self.layers['Attraction points']:
                self.add_points(f'{method} attraction',saved.attraction_points+offset,(.65,.69,.70),.015)
            if self.layers['Remaining points']:
                indices = remaining_at_round(saved,tree,self.round,self.results.removal_distance)
                self.add_points(f'{method} remaining',saved.attraction_points[indices]+offset,(.91,.52,.12),.029)
            if self.layers['Coverage difference'] and method in ('M1','M2'):
                m1,m2 = self.masks()
                self.add_points(f'{method} M2-only coverage',saved.evaluation_points[m2 & ~m1]+offset,GAIN_COLOR,.025)
                self.add_points(f'{method} M1-only coverage',saved.evaluation_points[m1 & ~m2]+offset,LOSS_COLOR,.025)
        self._frame_key = self.animation_key() if self.presentation else None

    def controls(self):
        if self.inspector is not None:
            self.inspector.controls()
            return
        gui,ps = self.gui,self.ps
        now = perf_counter()
        delta = now-self._last_frame
        self._last_frame = now
        if gui.IsKeyPressed(gui.ImGuiKey.ImGuiKey_H,False):
            self.toggle_panel()
        if gui.IsKeyPressed(gui.ImGuiKey.ImGuiKey_Space,False):
            if self.round == self.saved.max_round:
                self.set_round(0)
            self.playing = not self.playing
            self.last_step = now
        if self.playing and self.smooth and self.presentation:
            self.set_position(self.round+self.phase+(now-self.last_step)*self.speed)
            self.last_step = now
            if self.round == self.saved.max_round:
                self.playing = False
        elif self.playing and now-self.last_step >= 1/self.speed:
            self.set_round(self.round+max(1,int((now-self.last_step)*self.speed)))
            self.last_step = now
            if self.round == self.saved.max_round:
                self.playing = False
        size = ps.get_buffer_size()
        if size != self._window_size:
            self.reset_view()
        self._window_size = size
        if self.spinning:
            angle = min(delta,.1)*.35
            c,s = np.cos(angle),np.sin(angle)
            x,y,z = self.view_back
            self.view_back = np.array((c*x-s*y,s*x+c*y,z))
            self.view_right = np.cross((0,0,1),self.view_back)
            self.view_right /= np.linalg.norm(self.view_right)
            self.view_up = np.cross(self.view_back,self.view_right)
            ps.look_at(self._camera_target+self.scale*self.view_back,self._camera_target)
        if not self.panel_visible:
            return
        width,_ = ps.get_window_size()
        flags = gui.ImGuiWindowFlags_
        gui.SetNextWindowPos((width/2,12),gui.ImGuiCond_.ImGuiCond_Always,(.5,0))
        gui.SetNextWindowSize((min(width-24,1170),0),gui.ImGuiCond_.ImGuiCond_Always)
        gui.Begin('Garden comparison',flags=flags.ImGuiWindowFlags_NoDecoration|flags.ImGuiWindowFlags_NoMove|flags.ImGuiWindowFlags_AlwaysAutoResize)
        gui.TextUnformatted('GARDEN TREES  /  Space Colonization study')
        gui.SetNextItemWidth(145)
        changed,selected = gui.Combo('Scene',self.results.scenes.index(self.scene),self.results.scenes)
        if changed:
            scene = self.results.scenes[selected]
            seeds = self.results.seeds(scene)
            self.select(scene,self.seed if self.seed in seeds else seeds[0])
        gui.SameLine(spacing=16)
        seeds = self.results.seeds(self.scene)
        gui.SetNextItemWidth(90)
        changed,selected = gui.Combo('Seed',seeds.index(self.seed),[str(s) for s in seeds])
        if changed:
            self.select(self.scene,seeds[selected])
        gui.SameLine(spacing=16)
        if gui.Button('Reset view'):
            self.reset_view()
        gui.SameLine(spacing=16)
        capture = gui.Button('Export PNG')
        gui.SameLine(spacing=12)
        _,self.include_ui = gui.Checkbox('Include labels',self.include_ui)
        if width >= 1200:
            gui.SameLine(spacing=12)
        inspect = gui.Button('Inspect M2 decision')
        gui.Separator()
        if gui.Button('Pause' if self.playing else 'Play'):
            if self.round == self.saved.max_round:
                self.set_round(0)
            self.playing = not self.playing
            self.last_step = now
        gui.SameLine()
        if gui.Button('Start'):
            self.playing = False
            self.set_round(0)
        gui.SameLine()
        if gui.Button('Final'):
            self.playing = False
            self.set_round(self.saved.max_round)
        gui.SameLine(spacing=16)
        gui.SetNextItemWidth(260)
        changed,round_ = gui.SliderInt('Round',self.round,0,self.saved.max_round)
        if changed:
            self.playing = False
            self.set_round(round_)
        gui.SameLine(spacing=16)
        gui.SetNextItemWidth(105)
        _,self.speed = gui.SliderFloat('Rounds/s',self.speed,1.,20.,'%.0f')
        if width >= 1200:
            gui.SameLine(spacing=16)
        changed,self.presentation = gui.Checkbox('Garden view',self.presentation)
        if changed:
            self.rebuild()
            self.reset_view()
        if self.presentation:
            changed,self.foliage = gui.Checkbox('Leaves',self.foliage)
            gui.SameLine(spacing=16)
            gui.SetNextItemWidth(140)
            density_changed,selected = gui.Combo('Foliage', (3,5,7).index(self.leaf_density), ('Sparse','Natural','Lush'))
            if density_changed:
                self.leaf_density = (3,5,7)[selected]
            if changed or density_changed:
                self.rebuild()
        gui.SameLine(spacing=16)
        gui.SetNextItemWidth(110)
        changed, selected = gui.Combo('View', ('All',*METHODS).index(self.focus), ('All',*METHODS))
        if changed:
            self.focus = ('All',*METHODS)[selected]
            self.spinning = False
            self.rebuild()
            self.reset_view()
        if self.presentation:
            gui.SameLine(spacing=16)
            changed,self.studio = gui.Checkbox('Studio shading (wall outlines)',self.studio)
            if changed:
                self.rebuild()
        gui.SetNextItemWidth(110)
        changed, selected = gui.Combo('Camera', ('Oblique','Front','Top').index(self.view_preset), ('Oblique','Front','Top'))
        if changed:
            self.set_view_preset(('Oblique','Front','Top')[selected])
        gui.SameLine(spacing=16)
        changed,self.spinning = gui.Checkbox('Rotate single tree',self.spinning)
        if changed and self.spinning and self.focus == 'All':
            self.focus = 'M2'
            self.rebuild()
            self.reset_view()
        gui.SameLine(spacing=16)
        changed,self.smooth = gui.Checkbox('Smooth growth',self.smooth)
        if changed and not self.smooth:
            self.set_round(self.round)
        gui.SameLine(spacing=16)
        if gui.Button('Hide panel [H]'):
            self.toggle_panel()
        for index,label in enumerate(self.layers):
            if index and not (width < 1200 and index == 3):
                gui.SameLine(spacing=12)
            changed,enabled = gui.Checkbox(label,self.layers[label])
            if changed:
                self.layers[label] = enabled
                if label == 'Coverage difference' and enabled:
                    self.playing,self.round = False,self.saved.max_round
                    self.phase = 0.
                self.rebuild()
        gui.Separator()
        gui.TextUnformatted('FINAL METRICS from saved experiment | geometry follows the selected round')
        if gui.BeginTable('Methods',3,flags=gui.ImGuiTableFlags_.ImGuiTableFlags_SizingStretchSame):
            for method,label,color in zip(METHODS,METHOD_LABELS,METHOD_COLORS):
                gui.TableNextColumn()
                tree = self.saved.trees[method]
                stats = tree.stats
                gui.TextColored((*tuple(.35+.65*c for c in color),1.),f'{method}  {label}')
                gui.TextUnformatted(f"Coverage {float(stats['coverage']):.2%}  |  Time {float(stats['generation_ms']):.2f} ms")
                gui.TextUnformatted(f"Final: {stats['new_edges']} branches / {stats['intersecting_new_edges']} hits / {len(tree.batches)} rounds")
                n = visible_node_count(self.saved.seed_node_count,tree.batches,self.round)
                status = ('stopped: no new branches' if stats['termination']=='no_segments_added'
                          else 'iteration limit') if self.round >= len(tree.batches) else 'growing'
                gui.TextUnformatted(f'Now: {n-self.saved.seed_node_count} branches | {status}')
            gui.EndTable()
        gui.TextUnformatted('Gray: walls | Orange: intersections | Gold: redirected branches / remaining points')
        if self.presentation:
            gui.TextUnformatted('Wood and leaves are decorative; reported coverage measures the saved skeleton.')
        if self.phase > 0 and self.presentation:
            gui.TextUnformatted(f'Display interpolation: round {self.round} to {self.round+1}, {self.phase:.0%} | stored metrics unchanged')
        if self.layers['Coverage difference']:
            changed, self.check_walls = gui.Checkbox('Check wall occlusion', self.check_walls)
            if changed:
                self.rebuild()
            m1,m2 = self.masks()
            if width >= 1200:
                gui.SameLine(spacing=12)
            gui.TextUnformatted(f'Overlay: M1 {m1.mean():.2%} / M2 {m2.mean():.2%}   |   Saved metrics above use distance only')
            gain,loss = np.count_nonzero(m2 & ~m1),np.count_nonzero(m1 & ~m2)
            gui.TextUnformatted(f'Overlay: teal = M2 only ({gain}), pink = M1 only ({loss}) | net {(gain-loss)*100/len(m1):+.2f} pp')
        if self.layers['Redirected branches'] and self.saved.trees['M2'].redirected_nodes is None:
            gui.TextUnformatted('Older archive: no redirection trace. Rerun experiment for gold branch markers.')
        gui.TextUnformatted(f'Data: {self.results.directory.name} | evaluation radius {self.results.coverage_distance:.2f}')
        if self.export_status:
            gui.TextUnformatted(self.export_status)
        gui.End()
        if inspect:
            from .decision_viewer import DecisionInspector
            try:
                inspector = DecisionInspector(self)
                if inspector.events:
                    self.playing = False
                    self.inspector = inspector
                    inspector.select(0)
                else:
                    self.export_status = 'No blocked M2 proposals in this saved run.'
            except (OSError, ValueError) as error:
                self.export_status = f'Decision replay failed: {error}'
        if capture:
            try:
                path = export_png(ps,self.results.directory/'screenshots',self.scene,self.seed,
                                  label=f'_round{self.round}',include_ui=self.include_ui)
                self.export_status = f'Saved {path.name}'
                print(f'Saved screenshot: {path}',flush=True)
            except (OSError,RuntimeError) as error:
                self.export_status = f'Export failed: {error}'
                print(self.export_status,file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scene',default='narrow',help='Scene name from the saved experiment')
    parser.add_argument('--seed',type=int,default=DEFAULT_SEED)
    parser.add_argument('--results',type=Path,default=Path('results'))
    parser.add_argument('--presentation',action='store_true',help='Start with wood, leaves and garden surfaces')
    parser.add_argument('--studio',action='store_true',help='Soft ground shadows and wax leaves; walls shown as outlines')
    parser.add_argument('--no-leaves',action='store_true',help='Hide decorative leaves in garden view')
    parser.add_argument('--leaf-density',type=int,choices=(3,5,7),default=5,help='Leaves per visible twig segment')
    parser.add_argument('--focus',choices=('All',*METHODS),default='All',help='Compare all methods or focus on one tree')
    parser.add_argument('--camera',choices=('Oblique','Front','Top'),default='Oblique')
    parser.add_argument('--hide-panel',action='store_true',help='H restores controls; Space toggles playback')
    parser.add_argument('--discrete',action='store_true',help='Play only exact stored rounds')
    args = parser.parse_args()
    try:
        results = ResultSet(args.results)
        if (args.scene,args.seed) not in results.saved:
            parser.error(f'No saved pair for {args.scene}, seed {args.seed} in {args.results}')
    except (OSError,ValueError,KeyError) as error:
        parser.error(f'Could not load experiment: {error}')
    import polyscope as ps
    import polyscope.imgui as gui
    viewer = ComparisonViewer(ps,gui,results,args.scene,args.seed)
    viewer.presentation = args.presentation
    viewer.studio = args.studio
    viewer.foliage = not args.no_leaves
    viewer.leaf_density = args.leaf_density
    viewer.focus = args.focus
    viewer.panel_visible = not args.hide_panel
    viewer.smooth = not args.discrete
    viewer.initialize()
    if args.camera != 'Oblique':
        viewer.set_view_preset(args.camera)
    ps.show()


if __name__ == '__main__':
    main()
