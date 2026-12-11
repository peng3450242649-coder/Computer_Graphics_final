"""Compare batched display meshes to frozen scalar builders on archived trees."""
import importlib.util
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'code'))
from cg_tree.saved_results import ResultSet,visible_node_count
from cg_tree.foliage import leaf_mesh
from cg_tree.presentation_geometry import branch_mesh


def old_module(name,file):
    spec=importlib.util.spec_from_file_location(name,ROOT/'run_outputs/rendering_20261210/source_before'/file)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module


def main():
    old_leaves=old_module('scalar_foliage','foliage.py').leaf_mesh
    old_branches=old_module('scalar_branches','presentation_geometry.py').branch_mesh
    main=ResultSet(ROOT/'run_outputs/final_20261209')
    width=ResultSet(ROOT/'run_outputs/width_study_20261209')
    cases=[main.saved[s,42] for s in ('open','one-wall','narrow')]+[width.saved['corridor-0.60',12]]
    sources=[p for result in (main,width) for p in [*result.directory.glob('skeletons/*.npz'),result.directory/'runs.csv']]
    before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
    branches=leaves=0
    max_error=0.
    for saved in cases:
        for tree in saved.trees.values():
            for round_ in sorted(set((0,1,4,8,16,len(tree.batches)))):
                n=visible_node_count(saved.seed_node_count,tree.batches,round_)
                nodes=tree.nodes[:n]
                edges=tree.edges[tree.edges[:,1]<n]
                old,new=old_branches(nodes,edges),branch_mesh(nodes,edges)
                np.testing.assert_array_equal(old[1],new[1])
                np.testing.assert_array_equal(old[2],new[2])
                np.testing.assert_allclose(old[0],new[0],rtol=0,atol=2e-14)
                max_error=max(max_error,float(np.max(np.abs(old[0]-new[0]))))
                branches+=1
                for density in (3,5,7):
                    old,new=(builder(nodes,edges,saved.seed_node_count,saved.obstacles,density) for builder in (old_leaves,leaf_mesh))
                    for field in ('faces','attachments','slots','colors'):
                        np.testing.assert_array_equal(getattr(old,field),getattr(new,field))
                    for field in ('vertices','stems'):
                        a,b=getattr(old,field),getattr(new,field)
                        np.testing.assert_allclose(a,b,rtol=0,atol=2e-14)
                        if a.size:
                            max_error=max(max_error,float(np.max(np.abs(a-b))))
                    leaves+=1
    for path,digest in before.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    report=dict(branch_mesh_comparisons=branches,foliage_comparisons=leaves,
        topology_attachments_slots_colors_exact=True,max_coordinate_error=max_error,
        absolute_tolerance=2e-14,source_files_unchanged=len(sources))
    (ROOT/'run_outputs/rendering_20261210/geometry_verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report))


if __name__=='__main__':
    main()
