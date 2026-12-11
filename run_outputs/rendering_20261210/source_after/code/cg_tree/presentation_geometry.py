"""Display-only tapered branch meshes; evaluation still uses stored line segments."""
import numpy as np

BOX_FACES = np.array(((0,1,3),(0,3,2),(4,6,7),(4,7,5),(0,4,5),(0,5,1),
                      (2,3,7),(2,7,6),(0,2,6),(0,6,4),(1,5,7),(1,7,3)))


def branch_radii(node_count, edges):
    """Use terminal-descendant counts to taper the current visible tree."""
    children = np.bincount(edges[:, 0], minlength=node_count)
    leaves = (children == 0).astype(float)
    for parent, child in edges[::-1]:
        leaves[parent] += leaves[child]
    return np.minimum(.050, .006 + .006 * np.sqrt(leaves))


def branch_mesh(nodes, edges, sides=8, radii=None):
    if radii is None:
        radii = branch_radii(len(nodes), edges)
    parent, child = edges.T
    start, end = nodes[parent], nodes[child]
    axis = end-start
    axis /= np.linalg.norm(axis,axis=1)[:,None]
    tangent = np.cross(axis,np.eye(3)[np.argmin(np.abs(axis),axis=1)])
    tangent /= np.linalg.norm(tangent,axis=1)[:,None]
    bitangent = np.cross(axis,tangent)
    angles = np.arange(sides)*(2*np.pi/sides)
    ring = np.cos(angles)[None,:,None]*tangent[:,None,:] + np.sin(angles)[None,:,None]*bitangent[:,None,:]
    vertices = np.concatenate((start[:,None,:]+radii[parent,None,None]*ring,
                               end[:,None,:]+radii[child,None,None]*ring,
                               start[:,None,:],end[:,None,:]),axis=1).reshape(-1,3)
    k = np.arange(sides)
    next_ = (k+1)%sides
    local = np.stack((np.column_stack((k,next_,sides+next_)),
                      np.column_stack((k,sides+next_,sides+k)),
                      np.column_stack((np.full(sides,2*sides),next_,k)),
                      np.column_stack((np.full(sides,2*sides+1),sides+k,sides+next_))),axis=1).reshape(-1,3)
    faces = (local[None,:,:]+(2*sides+2)*np.arange(len(edges))[:,None,None]).reshape(-1,3)
    return vertices,faces,np.repeat(np.arange(len(edges)),sides*4)
