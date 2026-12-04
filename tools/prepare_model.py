"""Run with Blender --background --python this_file -- source.blend project_dir."""
import array
import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

source, project = map(Path, sys.argv[sys.argv.index('--') + 1:])
out = project / 'assets'
reports = project / 'artifacts'
out.mkdir(parents=True, exist_ok=True)
reports.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(source))
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
report = {'source_file': str(source), 'blender': bpy.app.version_string,
          'source': {'vertices': sum(len(o.data.vertices) for o in meshes),
                     'triangles': sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes),
                     'armatures': sum(o.type == 'ARMATURE' for o in bpy.context.scene.objects),
                     'actions': len(bpy.data.actions),
                     'shape_keys': sum(len(o.data.shape_keys.key_blocks) if o.data.shape_keys else 0 for o in meshes),
                     'meshes': []}}
for obj in meshes:
    mesh = obj.data
    n = len(mesh.vertices)
    parents = list(range(n))
    sizes = [1] * n

    def find(x):
        while parents[x] != x:
            parents[x] = parents[parents[x]]
            x = parents[x]
        return x

    edges = array.array('i', [0]) * (len(mesh.edges) * 2)
    mesh.edges.foreach_get('vertices', edges)
    for a, b in zip(edges[::2], edges[1::2]):
        ra, rb = find(a), find(b)
        if ra != rb:
            if sizes[ra] < sizes[rb]:
                ra, rb = rb, ra
            parents[rb] = ra
            sizes[ra] += sizes[rb]
    roots = np.fromiter((find(i) for i in range(n)), dtype=np.int32, count=n)
    ids, counts = np.unique(roots, return_counts=True)
    coords = np.empty(n * 3, dtype=np.float32)
    mesh.vertices.foreach_get('co', coords)
    coords = coords.reshape((-1, 3))
    components = []
    for ix in np.argsort(counts)[-12:][::-1]:
        pts = coords[roots == ids[ix]]
        components.append({'vertices': int(counts[ix]), 'min': pts.min(axis=0).tolist(),
                           'max': pts.max(axis=0).tolist()})
    report['source']['meshes'].append({'name': obj.name, 'connected_components': len(ids),
                                      'largest_components': components,
                                      'materials': [m.name for m in mesh.materials if m]})
    print('SOURCE_ANALYZED', obj.name, n, len(ids), flush=True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    decimate = obj.modifiers.new('RuntimeBudget', 'DECIMATE')
    decimate.ratio = min(1.0, 120000 / max(1, report['source']['triangles']))
    decimate.use_collapse_triangulate = True
    started = time.monotonic()
    bpy.ops.object.modifier_apply(modifier=decimate.name)
    print('DECIMATED', len(obj.data.polygons), round(time.monotonic() - started, 2), flush=True)

# Bake normalization into vertices; preserve source files on disk.
corners = [obj.matrix_world @ Vector(c) for obj in meshes for c in obj.bound_box]
lo = Vector([min(c[i] for c in corners) for i in range(3)])
hi = Vector([max(c[i] for c in corners) for i in range(3)])
center = (lo + hi) * .5
factor = 2.0 / (hi.z - lo.z)
for obj in meshes:
    matrix = obj.matrix_world.copy()
    for vertex in obj.data.vertices:
        vertex.co = (matrix @ vertex.co - center) * factor
    obj.matrix_world.identity()

images = []
for i, image in enumerate(bpy.data.images):
    if image.type != 'IMAGE' or image.size[0] == 0:
        continue
    before = list(image.size)
    if max(before) > 2048:
        ratio = 2048 / max(before)
        image.scale(round(before[0] * ratio), round(before[1] * ratio))
    image.filepath_raw = str(reports / ('texture-%d.png' % i))
    image.file_format = 'PNG'
    image.save()
    images.append({'name': image.name, 'original_size': before, 'size': list(image.size)})

bpy.ops.object.select_all(action='DESELECT')
for obj in meshes:
    obj.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out / 'whale.glb'), export_format='GLB',
                          use_selection=True, export_apply=True, export_animations=False,
                          export_cameras=False, export_lights=False, export_yup=True)
report['output'] = {'file': 'assets/whale.glb', 'bytes': (out / 'whale.glb').stat().st_size,
                    'vertices': sum(len(o.data.vertices) for o in meshes),
                    'triangles': sum(sum(len(p.vertices)-2 for p in o.data.polygons) for o in meshes),
                    'images': images, 'height': 2.0}
(reports / 'model-audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print('MODEL_AUDIT', json.dumps(report, ensure_ascii=False), flush=True)
