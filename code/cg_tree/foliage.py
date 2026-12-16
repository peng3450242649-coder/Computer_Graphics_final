"""Deterministic display leaves attached to the current visible twig geometry.

No attraction/evaluation points or future nodes are used. Leaf bounds touching a
wall are omitted for presentation; this is not part of the growth collision rule.
"""
from dataclasses import dataclass
import zlib

import numpy as np

from .collision import OBB, restore_boxes


LEAF_FACES = np.array(((0,2,1),(0,3,2),
    (1,2,5),(1,5,4),(2,3,6),(2,6,5),
    (4,5,8),(4,8,7),(5,6,9),(5,9,8),
    (7,8,10),(8,9,10)), dtype=np.int64)


@dataclass
class Foliage:
    vertices: np.ndarray
    faces: np.ndarray
    colors: np.ndarray
    stems: np.ndarray
    attachments: np.ndarray
    slots: np.ndarray

    @property
    def count(self):
        return len(self.attachments)


def leaf_mesh(nodes, edges, seed_node_count, obstacles=(), density=5, angles=None):
    """Decorate the last three visible segments of each twig, skipping seed wood.

    Geometry-derived random seeds give identical shared twigs identical leaves,
    independent of method labels, node numbering and playback navigation.
    Density 3/5/7 retains the same prefix of leaves on each eligible edge.
    """
    depth = np.zeros(len(nodes), dtype=np.int64)
    for parent, child in edges[::-1]:
        depth[parent] = max(depth[parent], depth[child] + 1)
    eligible = edges[(edges[:,1]>=seed_node_count) & (depth[edges[:,1]]<=2)]
    start,end = nodes[eligible[:,0]],nodes[eligible[:,1]]
    axis = end-start
    axis /= np.linalg.norm(axis,axis=1)[:,None]
    tangent = np.cross(axis,np.eye(3)[np.argmin(np.abs(axis),axis=1)])
    tangent /= np.linalg.norm(tangent,axis=1)[:,None]
    bitangent = np.cross(axis,tangent)
    # Keep the same per-edge random sequence and leaf ordering as the scalar version.
    keys = np.round(np.concatenate((start,end),axis=1),7).astype('<f8')
    random = np.array([np.random.default_rng(zlib.crc32(key.tobytes())).random((7,4))
                       for key in keys]).reshape(-1,7,4)[:,:density].reshape(-1,4)
    turn,size,tilt,shade = random.T
    slots = np.tile(np.arange(density),len(eligible))
    attachments = np.repeat(eligible[:,1],density)
    start,end,axis,tangent,bitangent = (np.repeat(a,density,axis=0) for a in (start,end,axis,tangent,bitangent))
    angle = slots*2.3999632297+turn*.65
    radial = np.cos(angle)[:,None]*tangent+np.sin(angle)[:,None]*bitangent
    attachment = start+(.25+.7*((slots*.61803398875)%1))[:,None]*(end-start)
    base = attachment+.035*radial
    forward = .85*radial+.35*axis+np.array((0.,0.,.28))
    forward /= np.linalg.norm(forward,axis=1)[:,None]
    side = np.cross(forward,np.array((0.,0.,1.)))
    vertical = np.linalg.norm(side,axis=1)<.01
    side[vertical] = tangent[vertical]
    side /= np.linalg.norm(side,axis=1)[:,None]
    normal = np.cross(side,forward)
    roll = (tilt-.5)*.9
    side,normal = (np.cos(roll)[:,None]*side+np.sin(roll)[:,None]*normal,
                   -np.sin(roll)[:,None]*side+np.cos(roll)[:,None]*normal)
    length = .20+.09*size
    t = np.array((.25,.50,.75))
    sine = np.sin(np.pi*t)[None,:,None]
    length = length[:,None,None]
    center = base[:,None,:]+t[None,:,None]*length*forward[:,None,:]+.10*length*sine*normal[:,None,:]
    width = length*.30*sine**.8
    middle = np.stack((center-width*side[:,None,:],center+.08*length*sine*normal[:,None,:],
                       center+width*side[:,None,:]),axis=2).reshape(len(base),9,3)
    tip = base+length[:,0,:]*forward-.035*length[:,0,:]*normal
    blades = np.concatenate((base[:,None,:],middle,tip[:,None,:]),axis=1)
    low = np.minimum(blades.min(axis=1),attachment)
    high = np.maximum(blades.max(axis=1),attachment)
    walls = np.asarray(obstacles).reshape(-1,2,3)
    touching = np.all(high[:,None,:]>=walls[None,:,0,:],axis=2) & np.all(low[:,None,:]<=walls[None,:,1,:],axis=2)
    if angles is not None:
        for i, box in enumerate(restore_boxes(walls, angles)):
            if isinstance(box, OBB):
                local = box.local(np.concatenate((blades, attachment[:, None, :]), axis=1))
                touching[:, i] = (np.all(local.max(axis=1) >= box.slabs.lower, axis=1)
                                  & np.all(local.min(axis=1) <= box.slabs.upper, axis=1))
    keep = ~touching.any(axis=1)
    green = np.array((.16,.36,.12))+shade[:,None]*np.array((.16,.18,.06))
    colors = green[:,None,:]*np.array([1.06,.94]*6)[None,:,None]
    count = np.count_nonzero(keep)
    faces = (LEAF_FACES[None,:,:] + 11*np.arange(count)[:,None,None]).reshape(-1,3)
    return Foliage(blades[keep].reshape(-1,3),faces,colors[keep].reshape(-1,3),
                   np.stack((attachment,base),axis=1)[keep],attachments[keep],slots[keep])
