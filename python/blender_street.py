# SPDX-License-Identifier: GPL-3.0-or-later
"""Render a town at eye height.

    blender -b --factory-startup --python python/blender_street.py -- \\
        --town town.pickle --roads roads.json --wires wires.json --drops drops.json \\
        --output street.png --camera 6 1 2.4 0 2 90

``town.pickle`` comes from ``build_town.py``, ``drops.json`` from ``connect_town.py``, the
roads and wires from ``tools/wire_roads``.

The camera is x, y, height, heading (0 = along +x, positive to the left), pitch and the
horizontal field of view in degrees, as in a street view, so that photos of a similar
road can be put beside it.
"""
import argparse
import json
import math
from pathlib import Path
import pickle
import sys

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1]/'addon')]
import bpy
import numpy as np

from street import materials, plants as grown
from street.equipment import own_pole
from street.parts import Parts
from street.surface import Faces, laid, rises


def add(parts, name, collection):
    made = add.materials
    vertices, faces, slots, index, flow, at, up = [], [], [], [], [], [], []
    for key, (points, polygons) in parts.faces.items():
        if not polygons:
            continue
        if key not in made:
            made[key] = materials.make(key)
        start = len(vertices)
        vertices += points
        faces += [tuple(start+i for i in f) for f in polygons]
        sources = parts.water.get(key, {})
        for i, f in enumerate(polygons):
            flow += water([points[k] for k in f], sources.get(i, (0., False)))
        flat = Faces(points, polygons)
        at.append(laid(parts, key, flat))
        up.append(rises(flat))
        index += [len(slots)]*len(polygons)
        slots.append(made[key])
    if not faces:
        return
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    for m in slots:
        mesh.materials.append(m)
    mesh.polygons.foreach_set('material_index', index)
    mesh.attributes.new('flow', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', flow)
    mesh.attributes.new('rise', 'FLOAT', 'CORNER').data.foreach_set('value', np.concatenate(up))
    finish(mesh, np.concatenate(at))
    collection.objects.link(bpy.data.objects.new(name, mesh))


def finish(mesh, at):
    """The place of each corner on its pattern, and round things shaded round: faces that share
    corners and turn by less than an eighth of a circle and a little are one surface."""
    mesh.attributes.new('laid', 'FLOAT2', 'CORNER').data.foreach_set('vector', at.ravel())
    mesh.polygons.foreach_set('use_smooth', [True]*len(mesh.polygons))
    mesh.set_sharp_from_angle(angle=math.radians(ROUND))
    mesh.update()


add.materials = {}
ROUND = 61            # degrees: six sides are enough for a thin pipe


def water(points, source):
    """What the dirt needs to know at each corner of an upright face: how far the water has
    run from the upper edge, how far the ends of that edge are, and whether it is a sill."""
    top = max(p[2] for p in points)
    if source is None or top-min(p[2] for p in points) < .02:
        return [9., 9., 9., 0.]*len(points)
    a, b = max(((p, q) for p in points for q in points), key=lambda e: math.dist(e[0][:2], e[1][:2]))
    rise, sill = source
    return [x for p in points for x in (rise+top-p[2], math.dist(p[:2], a[:2]), math.dist(p[:2], b[:2]), float(sill))]


def plants(names):
    """One mesh for each plant in use, to be placed many times: stems, pots and fruits, and the leaves
    with their colours and the soft light of the whole plant."""
    kinds = {}
    for name in names:
        plant, parts = grown.plant(name), Parts()
        for color, line, radii, sides in plant.stems:
            parts.tube(('ceramic', color, .25) if sides > 12 else ('bark', color), line, radii, sides)
        for color, x, y, z, radius in plant.fruits:
            turns = [math.pi*k/5 for k in range(6)]
            parts.tube(('plastic', color), [(x, y, z-radius*math.cos(t)) for t in turns], [max(radius*math.sin(t), 1e-4) for t in turns], 8, False)
        hidden = kinds[name] = bpy.data.collections.new('plant '+name)
        add(parts, name, hidden)
        points, counts, colors, normals = [], [], [], []
        for leaves in plant.leaves:
            for side in grown.outline(leaves):
                count, corners = side.shape[:2]
                points.append(side.reshape(-1, 3))
                counts.append(np.full(count, corners))
                colors.append(np.repeat(np.concatenate((leaves.color[:count]**2.2, np.ones((count, 1))), 1), corners, axis=0))
                normals.append(np.repeat(leaves.out[:count]/np.maximum(np.linalg.norm(leaves.out[:count], axis=1), 1e-9)[:, None], corners, axis=0))
        if not points:
            continue
        points, counts = np.concatenate(points), np.concatenate(counts)
        mesh = bpy.data.meshes.new(name+' leaves')
        mesh.vertices.add(len(points))
        mesh.vertices.foreach_set('co', points.ravel())
        mesh.loops.add(len(points))
        mesh.loops.foreach_set('vertex_index', np.arange(len(points)))
        mesh.polygons.add(len(counts))
        mesh.polygons.foreach_set('loop_start', np.cumsum(counts)-counts)
        mesh.attributes.new('tone', 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.concatenate(colors).ravel())
        mesh.attributes.new('towards', 'FLOAT_VECTOR', 'POINT').data.foreach_set('vector', np.concatenate(normals).ravel())
        if ('leaf',) not in add.materials:
            add.materials['leaf',] = materials.make(('leaf',))
        mesh.materials.append(add.materials['leaf',])
        mesh.update()
        mesh.validate()
        hidden.objects.link(bpy.data.objects.new(name+' leaves', mesh))
    return kinds


SURFACES = {1: ('asphalt', ''), 2: ('tiles', '#8c8982'), 3: ('concrete', '#96928a', .6), 4: ('soil', 'earth'), 5: ('concrete', '#86847b', .8)}


def roads(data):
    """The meshes of wire, one Parts for each kind of thing that lies on the ground."""
    parts = Parts()
    for group in 'segment_meshes', 'connection_meshes', 'junction_meshes', 'marking_meshes':
        for mesh in data[group]:
            points, indices = mesh['vertices'], mesh['indices']
            for domain, style, start, count in mesh['groups']:
                material = SURFACES[style] if domain == 'surface' else ('paintline', '')
                vertices, faces = parts.faces.setdefault(material, ([], []))
                index = {}
                for k in range(start, start+count, 3):
                    face = []
                    for i in indices[k:k+3]:
                        if i not in index:
                            index[i] = len(vertices)
                            vertices.append(tuple(points[i]))
                        face.append(index[i])
                    faces.append(tuple(face))
    return parts


METALS = {'galv': '#9fa3a3', '亜鉛めっき': '#9a9e9d', '柱頂 亜鉛めっき': '#9fa3a3', 'dark': '#2c2f30'}


def _on_pole(shape):
    """Our surface for a named material of wire; signs keep the picture that wire has for them."""
    name = shape['material'].split('.')[0]
    if name.startswith('mat_concrete'):
        return 'concrete', '#a09d95', .35
    if name in METALS:
        return 'metal', METALS[name]
    if 'picture' in shape:
        return 'picture', shape['picture']
    color = '#%02x%02x%02x' % tuple(round(255*(12.92*c if c < .0031308 else 1.055*c**(1/2.4)-.055)) for c in shape['color'])
    return ('ceramic' if name in ('porcelain', '玉碍子 釉薬') else 'plastic'), color


def lines(wires, folder, collection):
    """Poles, fittings and cables as wire has decided them."""
    parts = Parts()
    for cable in wires['cables']:
        sides = 6 if cable['radius'] > .007 else 4
        r, g, b = (cable['color'] >> k & 255 for k in (24, 16, 8))
        # Bare aluminium keeps its colour, sheaths are black whatever wire marks them with.
        material = ('metal', f'#{r:02x}{g:02x}{b:02x}') if min(r, g, b) > 150 else ('rubber', '#17171a')
        parts.tube(material, cable['points'], cable['radius'], sides, False)
    add(parts, 'cables', collection)
    models = {}
    for key, shapes in wires['shapes'].items():
        hidden = models[key] = bpy.data.collections.new('pole '+key)
        for shape in shapes:
            mesh = bpy.data.meshes.new(key)
            mesh.from_pydata(shape['vertices'], [], shape['faces'])
            if 'uv' in shape:
                layer = mesh.uv_layers.new()
                for loop in mesh.loops:
                    layer.data[loop.index].uv = shape['uv'][loop.vertex_index]
            material = _on_pole(shape)
            if material not in add.materials:
                add.materials[material] = (materials.picture(folder/material[1]) if material[0] == 'picture' else materials.make(material))
            mesh.materials.append(add.materials[material])
            finish(mesh, laid(Parts(), None, Faces(shape['vertices'], shape['faces'])))
            hidden.objects.link(bpy.data.objects.new(key, mesh))
    for i, (key, x, y, z, *turn, a, b, c) in enumerate(wires['placed']):
        o = bpy.data.objects.new(f'{key} {i}', None)
        o.instance_type, o.instance_collection = 'COLLECTION', models[key]
        o.location, o.scale, o.rotation_euler = (x, y, z), (a, b, c), tuple(map(math.radians, turn))
        collection.objects.link(o)


def service(drops, collection):
    parts = Parts()
    for drop in drops.values():
        for k, line in enumerate(drop['lines']):
            parts.tube(('rubber', '#17171a'), line, .007 if k == 0 else .0035, 5, False)
            # A shackle insulator on a small bracket, a clamp for the telephone line.
            (x, y, z), (u, v, _) = line[-1], line[-2]
            size = math.dist((x, y), (u, v))
            dx, dy = (u-x)/size, (v-y)/size
            parts.tube(('metal', '#9a9d9c'), [(x-.09*dx, y-.09*dy, z), (x+.03*dx, y+.03*dy, z)], .008, 6)
            if k == 0:
                parts.tube(('ceramic', '#d5d3cc'), [(x, y, z-.035), (x, y, z-.012), (x, y, z+.012), (x, y, z+.035)], [.028, .018, .018, .028], 10)
        if 'own' in drop:
            own_pole(parts, **drop['own'])
        if drop['run']:
            parts.tube(('plastic', '#b9b4a8'), drop['run'], .008, 6)
    add(parts, 'service drops', collection)


def build(town, data, wires, drops, folder):
    scene = bpy.context.scene
    for o in tuple(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    props = []
    for house in town.houses:
        add(house.parts, house.place.key, scene.collection)
        props += house.props
    for ground in town.grounds:
        add(ground.parts, ground.place.key, scene.collection)
        props += ground.props
    base = Parts()
    base.polygon(('soil', 'field'), ((-600, -600), (800, -600), (800, 800), (-600, 800)), -.2)
    add(roads(data), 'roads', scene.collection)
    add(base, 'ground', scene.collection)
    lines(wires, folder, scene.collection)
    service(drops, scene.collection)
    kinds = plants(sorted({p[0] for p in props}))
    for i, (kind, x, y, z, size, turn, lean) in enumerate(props):
        o = bpy.data.objects.new(f'{kind} {i}', None)
        o.instance_type, o.instance_collection = 'COLLECTION', kinds[kind]
        o.location, o.scale, o.rotation_euler = (x, y, z), (size,)*3, (lean, 0, turn)
        scene.collection.objects.link(o)


def camera(x, y, z, heading, pitch, view):
    data = bpy.data.cameras.new('camera')
    data.angle = math.radians(view)
    o = bpy.data.objects.new('camera', data)
    o.location = x, y, z
    o.rotation_euler = math.radians(90+pitch), 0, math.radians(heading-90)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.scene.camera = o


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--town', type=Path, required=True)
    parser.add_argument('--roads', type=Path, required=True)
    parser.add_argument('--wires', type=Path, required=True)
    parser.add_argument('--drops', type=Path, required=True)
    parser.add_argument('--camera', type=float, nargs=6, action='append', metavar=('X', 'Y', 'Z', 'HEADING', 'PITCH', 'VIEW'))
    parser.add_argument('--samples', type=int, default=96)
    parser.add_argument('--size', type=int, nargs=2, default=(1210, 908))
    parser.add_argument('--clouds', type=float, default=.55)
    parser.add_argument('--blend', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    data, wires, drops = (json.loads(p.read_text(encoding='utf-8')) for p in (args.roads, args.wires, args.drops))
    build(pickle.loads(args.town.read_bytes()), data, wires, drops['drops'], args.wires.resolve().with_suffix(''))
    print('built', flush=True)
    materials.sky(math.radians(47), math.radians(205), args.clouds, .16)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples, scene.cycles.use_denoising = args.samples, True
    scene.cycles.max_bounces, scene.cycles.transparent_max_bounces = 7, 24
    preferences = bpy.context.preferences.addons['cycles'].preferences
    for backend in ('OPTIX', 'CUDA'):
        try:
            preferences.compute_device_type = backend
            preferences.get_devices()
            for d in preferences.devices:
                d.use = d.type == backend
            scene.cycles.device = 'GPU'
            break
        except TypeError:
            continue
    scene.render.resolution_x, scene.render.resolution_y = args.size
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = .3
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(args.blend.resolve()))
    import time
    for i, c in enumerate(args.camera or [(6, -2.6, 2.4, 0, 2, 90)]):
        camera(*c)
        scene.render.filepath = str(args.output.resolve().with_stem(f'{args.output.stem}_{i}'))
        start = time.time()
        bpy.ops.render.render(write_still=True)
        print('rendered', i, round(time.time()-start), 's', flush=True)


if __name__ == '__main__':
    main()
