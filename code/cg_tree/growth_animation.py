"""Display interpolation between archived rounds, never an input to evaluation."""
from dataclasses import dataclass
import numpy as np
from .foliage import Foliage, LEAF_FACES, leaf_mesh
from .presentation_geometry import branch_radii
from .saved_results import visible_node_count


def ease(value):
    return value*value*(3-2*value)


@dataclass
class GrowthFrame:
    nodes: np.ndarray
    edges: np.ndarray
    radii: np.ndarray
    leaves: Foliage | None


class GrowthTransition:
    """Cache two exact round endpoints; smoothly grow new edges and leaf blades."""
    def __init__(self, saved, tree, round_, density=5, foliage=True):
        self.frames = []
        for r in (round_,round_+1):
            n = visible_node_count(saved.seed_node_count,tree.batches,r)
            nodes = tree.nodes[:n]
            edges = tree.edges[tree.edges[:,1]<n]
            leaves = leaf_mesh(nodes,edges,saved.seed_node_count,saved.obstacles,density,getattr(saved, "angles", None)) if foliage else None
            self.frames.append(GrowthFrame(nodes,edges,branch_radii(n,edges),leaves))
        self.old,self.new = self.frames
        self.old_n = len(self.old.nodes)
        self.parents = np.full(len(self.new.nodes),-1,dtype=int)
        self.parents[self.new.edges[:,1]] = self.new.edges[:,0]
        if foliage:
            new_keys=set(zip(self.new.leaves.attachments,self.new.leaves.slots))
            old_keys=set(zip(self.old.leaves.attachments,self.old.leaves.slots))
            self.retiring=np.array([i for i,key in enumerate(zip(self.old.leaves.attachments,self.old.leaves.slots)) if key not in new_keys],dtype=int)
            self.appearing=np.array([key not in old_keys for key in zip(self.new.leaves.attachments,self.new.leaves.slots)])

    def at(self, fraction):
        if fraction <= 0:
            return self.old
        if fraction >= 1:
            return self.new
        t=ease(fraction)
        nodes=self.new.nodes.copy()
        parents=self.parents[self.old_n:]
        nodes[self.old_n:]=self.new.nodes[parents]+t*(nodes[self.old_n:]-self.new.nodes[parents])
        old_radii=np.pad(self.old.radii,(0,len(nodes)-self.old_n))
        radii=(1-t)*old_radii+t*self.new.radii
        leaves=None
        if self.new.leaves is not None:
            old,new=self.old.leaves,self.new.leaves
            blades=new.vertices.reshape(-1,11,3).copy()
            stems=new.stems.copy()
            scales=np.where(self.appearing,ease(max(0.,(fraction-.25)/.75)),1.)
            moving=new.attachments>=self.old_n
            anchors=stems[:,0].copy()
            p=self.parents[new.attachments[moving]]
            anchors[moving]=self.new.nodes[p]+t*(anchors[moving]-self.new.nodes[p])
            blades=anchors[:,None,:]+(blades-stems[:,0,None,:])*scales[:,None,None]
            stems[:,1]=anchors+(stems[:,1]-stems[:,0])*scales[:,None]
            stems[:,0]=anchors
            ids=self.retiring
            retired_anchors=old.stems[ids,0]
            retired=retired_anchors[:,None,:]+(old.vertices.reshape(-1,11,3)[ids]-retired_anchors[:,None,:])*(1-t)
            retired_stems=retired_anchors[:,None,:]+(old.stems[ids]-retired_anchors[:,None,:])*(1-t)
            # Omit zero-size leaves during the initial quarter of a transition.
            keep=scales>0
            vertices=np.concatenate((blades[keep],retired)).reshape(-1,3)
            stems=np.concatenate((stems[keep],retired_stems))
            colors=np.concatenate((new.colors.reshape(-1,12,3)[keep],old.colors.reshape(-1,12,3)[ids])).reshape(-1,3)
            count=len(stems)
            faces=(LEAF_FACES[None,:,:]+11*np.arange(count)[:,None,None]).reshape(-1,3)
            leaves=Foliage(vertices,faces,colors,stems,
                np.concatenate((new.attachments[keep],old.attachments[ids])),
                np.concatenate((new.slots[keep],old.slots[ids])))
        return GrowthFrame(nodes,self.new.edges,radii,leaves)
