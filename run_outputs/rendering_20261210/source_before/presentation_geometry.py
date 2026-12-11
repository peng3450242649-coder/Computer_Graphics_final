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
    angles = np.arange(sides) * (2*np.pi/sides)
    vertices, faces, edge_indices = [], [], []
    for index, (parent, child) in enumerate(edges):
        start, end = nodes[parent], nodes[child]
        axis = end - start
        axis /= np.linalg.norm(axis)
        tangent = np.cross(axis, np.eye(3)[np.argmin(np.abs(axis))])
        tangent /= np.linalg.norm(tangent)
        bitangent = np.cross(axis, tangent)
        ring = np.cos(angles)[:, None]*tangent + np.sin(angles)[:, None]*bitangent
        base = len(vertices)
        vertices.extend(start + radii[parent]*ring)
        vertices.extend(end + radii[child]*ring)
        vertices.extend((start, end))
        for k in range(sides):
            next_ = (k+1) % sides
            faces.extend(((base+k,base+next_,base+sides+next_),
                          (base+k,base+sides+next_,base+sides+k),
                          (base+2*sides,base+next_,base+k),
                          (base+2*sides+1,base+sides+k,base+sides+next_)))
            edge_indices.extend((index,)*4)
    return np.asarray(vertices), np.asarray(faces, dtype=np.int64), np.asarray(edge_indices)
