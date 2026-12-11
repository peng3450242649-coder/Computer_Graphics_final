"""Deterministic display leaves attached to the current visible twig geometry.

No attraction/evaluation points or future nodes are used. Leaf bounds touching a
wall are omitted for presentation; this is not part of the growth collision rule.
"""
from dataclasses import dataclass
import zlib

import numpy as np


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


def leaf_mesh(nodes, edges, seed_node_count, obstacles=(), density=5):
    """Decorate the last three visible segments of each twig, skipping seed wood.

    Geometry-derived random seeds give identical shared twigs identical leaves,
    independent of method labels, node numbering and playback navigation.
    Density 3/5/7 retains the same prefix of leaves on each eligible edge.
    """
    depth = np.zeros(len(nodes), dtype=np.int64)
    for parent, child in edges[::-1]:
        depth[parent] = max(depth[parent], depth[child] + 1)
    vertices, colors, stems, attachments, slots = [], [], [], [], []
    for parent, child in edges:
        if child < seed_node_count or depth[child] > 2:
            continue
        start, end = nodes[parent], nodes[child]
        axis = end - start
        axis = axis / np.linalg.norm(axis)
        tangent = np.cross(axis, np.eye(3)[np.argmin(np.abs(axis))])
        tangent /= np.linalg.norm(tangent)
        bitangent = np.cross(axis, tangent)
        key = np.round(np.concatenate((start, end)), 7).astype('<f8').tobytes()
        random = np.random.default_rng(zlib.crc32(key)).random((7, 4))
        for k, (turn, size, tilt, shade) in enumerate(random[:density]):
            angle = k * 2.3999632297 + turn * .65
            radial = np.cos(angle)*tangent + np.sin(angle)*bitangent
            attachment = start + (.25 + .7*((k*.61803398875) % 1))*(end-start)
            base = attachment + .035*radial
            forward = .85*radial + .35*axis + np.array((0., 0., .28))
            forward /= np.linalg.norm(forward)
            side = np.cross(forward, np.array((0., 0., 1.)))
            if np.linalg.norm(side) < .01:
                side = tangent.copy()
            side /= np.linalg.norm(side)
            normal = np.cross(side, forward)
            roll = (tilt-.5)*.9
            side, normal = (np.cos(roll)*side + np.sin(roll)*normal,
                            -np.sin(roll)*side + np.cos(roll)*normal)
            length = .20 + .09*size
            half_width = length*.30
            blade = [base]
            for t in (.25, .50, .75):
                center = base + t*length*forward + .10*length*np.sin(np.pi*t)*normal
                width = half_width*np.sin(np.pi*t)**.8
                blade.extend((center-width*side, center+.08*length*np.sin(np.pi*t)*normal,
                              center+width*side))
            blade.append(base + length*forward - .035*length*normal)
            blade = np.asarray(blade)
            low = np.minimum(blade.min(axis=0), attachment)
            high = np.maximum(blade.max(axis=0), attachment)
            if any(np.all(high >= lower) and np.all(low <= upper) for lower, upper in obstacles):
                continue
            vertices.append(blade)
            # A folded midrib and slightly different two halves catch the light.
            green = np.array((.16, .36, .12)) + shade*np.array((.16, .18, .06))
            colors.extend(green * np.array([1.06,.94]*6)[:, None])
            stems.append((attachment, base))
            attachments.append(child)
            slots.append(k)
    count = len(vertices)
    faces = (LEAF_FACES[None,:,:] + 11*np.arange(count)[:,None,None]).reshape(-1,3)
    return Foliage(np.asarray(vertices).reshape(-1,3), faces,
                   np.asarray(colors).reshape(-1,3), np.asarray(stems).reshape(-1,2,3),
                   np.asarray(attachments, dtype=np.int64), np.asarray(slots, dtype=np.int64))
