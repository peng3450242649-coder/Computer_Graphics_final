"""Explore paired tree skeletons, growth rounds and final canopy coverage."""
import argparse
from itertools import count, product
from pathlib import Path
import sys
from time import perf_counter
import numpy as np
from PIL import Image
from .metrics import covered_point_mask
from .saved_results import ResultSet, remaining_at_round, visible_node_count
from .sca import METHODS
from .scenes import DEFAULT_SEED
from .presentation_geometry import BOX_FACES, branch_mesh
from .foliage import leaf_mesh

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
        self.playing, self.speed, self.last_step = False, 6.0, perf_counter()
        self.layers = {'Walls': True, 'Target crown': False, 'Attraction points': False,
                       'Remaining points': False, 'Redirected branches': False, 'Coverage difference': False}
        self.include_ui, self.export_status, self.coverage_masks = True, '', None
        self.inspector = None
        self.presentation = False
        self.foliage = True
        self.leaf_density = 5
        self.leaf_counts = {}
        self.focus = 'All'
        points = []
        for saved in results.saved.values():
            points.extend(t.nodes for t in saved.trees.values())
            points.append(saved.obstacles.reshape(-1, 3))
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

    def reset_view(self, reserve_ui=True):
        points = self.points
        if self.presentation:
            base = np.asarray(list(product((-2.06,2.06),(-1.86,1.86),(-.15,0.))))
            points = np.vstack((points,base))
        horizontal, vertical, depth = (points @ basis for basis in (VIEW_RIGHT,VIEW_UP,VIEW_BACK))
        center = (horizontal.min()+horizontal.max())/2*VIEW_RIGHT
        center += (vertical.min()+vertical.max())/2*VIEW_UP
        center += (depth.min()+depth.max())/2*VIEW_BACK
        width, height = self.ps.get_buffer_size()
        spread = 2*self.spacing if self.focus == 'All' else 0
        half_height = max(np.ptp(vertical),(np.ptp(horizontal)+spread)/(width/height))*(.76 if reserve_ui else .57)
        if reserve_ui:
            center += .32*half_height*VIEW_UP
        self.ps.set_view_projection_mode('orthographic')
        self.ps.look_at(center+self.scale*VIEW_BACK, center)
        self.ps.set_vertical_fov_degrees(np.degrees(2*np.arctan(half_height/(2*self.scale))))

    def select(self, scene, seed):
        self.scene, self.seed = scene, seed
        self.round, self.playing = self.saved.max_round, False
        self.coverage_masks, self.export_status = None, ''
        self.rebuild()

    def set_round(self, round_):
        self.round = max(0, min(round_, self.saved.max_round))
        if self.round < self.saved.max_round:
            self.layers['Coverage difference'] = False
        self.rebuild()

    def masks(self):
        if self.coverage_masks is None:
            s = self.saved
            self.coverage_masks = tuple(covered_point_mask(s.evaluation_points, s.trees[m].nodes,
                s.trees[m].edges, self.results.coverage_distance) for m in ('M1','M2'))
        return self.coverage_masks

    def add_points(self, name, points, color, radius=.022):
        if len(points):
            cloud = self.ps.register_point_cloud(name, points, color=color)
            cloud.set_radius(radius, relative=False)

    def rebuild(self):
        ps, saved = self.ps, self.saved
        ps.remove_all_structures()
        self.leaf_counts = {}
        for index, (method, color) in enumerate(zip(METHODS,METHOD_COLORS)):
            if self.focus != 'All' and method != self.focus:
                continue
            tree = saved.trees[method]
            offset = (index-1)*self.spacing*VIEW_RIGHT if self.focus == 'All' else np.zeros(3)
            n = visible_node_count(saved.seed_node_count,tree.batches,self.round)
            edges = tree.edges[tree.edges[:,1] < n]
            network = ps.register_curve_network(method,tree.nodes[:n]+offset,edges,color=color)
            network.set_enabled(not self.presentation)
            network.set_radius(.018,relative=False)
            colors = np.tile(color,(len(edges),1))
            if self.layers['Redirected branches'] and tree.redirected_nodes is not None:
                colors[np.isin(edges[:,1],tree.redirected_nodes)] = REDIRECT_COLOR
            colors[np.isin(edges[:,1],tree.hits[:,1])] = HIT_COLOR
            network.add_color_quantity('Branch policy',colors,defined_on='edges',enabled=True)
            if self.presentation:
                vertices, faces, owners = branch_mesh(tree.nodes[:n], edges)
                mesh = ps.register_surface_mesh(f'{method} tapered branches', vertices+offset, faces, smooth_shade=True)
                wood = np.tile((.34,.23,.14), (len(edges),1))
                if self.layers['Redirected branches'] and tree.redirected_nodes is not None:
                    wood[np.isin(edges[:,1],tree.redirected_nodes)] = REDIRECT_COLOR
                wood[np.isin(edges[:,1],tree.hits[:,1])] = HIT_COLOR
                mesh.add_color_quantity('Branch policy', wood[owners], defined_on='faces', enabled=True)
                if self.foliage:
                    leaves = leaf_mesh(tree.nodes[:n], edges, saved.seed_node_count,
                                       saved.obstacles, self.leaf_density)
                    self.leaf_counts[method] = leaves.count
                    if leaves.count:
                        surface = ps.register_surface_mesh(f'{method} leaves', leaves.vertices+offset,
                                                           leaves.faces, smooth_shade=False)
                        surface.add_color_quantity('Leaf tones', leaves.colors, defined_on='faces', enabled=True)
                        petioles = ps.register_curve_network(f'{method} leaf stems',
                            leaves.stems.reshape(-1,3)+offset, np.arange(2*leaves.count).reshape(-1,2),
                            color=(.31,.36,.15))
                        petioles.set_radius(.0025, relative=False)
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
                for number,(lower,upper) in enumerate(saved.obstacles):
                    corners = np.asarray(list(product(*zip(lower,upper))))
                    wall = ps.register_curve_network(f'{method} wall {number}',corners+offset,BOX_EDGES,color=WALL_COLOR)
                    wall.set_radius(.010,relative=False)
                    if self.presentation:
                        wall.set_radius(.005,relative=False)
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

    def controls(self):
        if self.inspector is not None:
            self.inspector.controls()
            return
        gui,ps = self.gui,self.ps
        now = perf_counter()
        if self.playing and now-self.last_step >= 1/self.speed:
            self.set_round(self.round+max(1,int((now-self.last_step)*self.speed)))
            self.last_step = now
            if self.round == self.saved.max_round:
                self.playing = False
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
        gui.SameLine(spacing=16)
        changed,self.presentation = gui.Checkbox('Garden view',self.presentation)
        if changed:
            self.rebuild()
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
            self.rebuild()
            self.reset_view()
        for index,label in enumerate(self.layers):
            if index:
                gui.SameLine(spacing=12)
            changed,enabled = gui.Checkbox(label,self.layers[label])
            if changed:
                self.layers[label] = enabled
                if label == 'Coverage difference' and enabled:
                    self.playing,self.round = False,self.saved.max_round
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
        if self.layers['Coverage difference']:
            m1,m2 = self.masks()
            gain,loss = np.count_nonzero(m2 & ~m1),np.count_nonzero(m1 & ~m2)
            gui.TextUnformatted(f'FINAL coverage: teal = M2 only ({gain}), pink = M1 only ({loss}) | net {(gain-loss)*100/len(m1):+.2f} pp')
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
    parser.add_argument('--no-leaves',action='store_true',help='Hide decorative leaves in garden view')
    parser.add_argument('--leaf-density',type=int,choices=(3,5,7),default=5,help='Leaves per visible twig segment')
    parser.add_argument('--focus',choices=('All',*METHODS),default='All',help='Compare all methods or focus on one tree')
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
    viewer.foliage = not args.no_leaves
    viewer.leaf_density = args.leaf_density
    viewer.focus = args.focus
    viewer.initialize()
    ps.show()


if __name__ == '__main__':
    main()
