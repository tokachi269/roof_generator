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
import bmesh
import bpy

from street import chance, materials
from street.parts import Parts


def add(parts, name, collection):
    made = add.materials
    for smooth in (0, 1, 2):
        vertices, faces, slots, index, flow = [], [], [], [], []
        for key, (points, polygons) in parts.faces.items():
            if 2*(key[0] in ('car', 'car glass', 'headlamp', 'tarp')) + (key[0] in ('rubber', 'ceramic', 'cloth', 'lace')) != smooth:
                continue
            if key not in made:
                made[key] = materials.make(key)
            start = len(vertices)
            vertices += points
            faces += [tuple(start+i for i in f) for f in polygons]
            sources = parts.water.get(key, {})
            for i, f in enumerate(polygons):
                flow += water([points[k] for k in f], sources.get(i, (0., False)))
            index += [len(slots)]*len(polygons)
            slots.append(made[key])
        if not faces:
            continue
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices, [], faces)
        for m in slots:
            mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index', index)
        mesh.attributes.new('flow', 'FLOAT_COLOR', 'CORNER').data.foreach_set('color', flow)
        mesh.polygons.foreach_set('use_smooth', [True]*len(faces))
        if smooth == 2:
            whole = bmesh.new()
            whole.from_mesh(mesh)
            bmesh.ops.remove_doubles(whole, verts=whole.verts, dist=1e-4)
            whole.to_mesh(mesh)
            whole.free()
        if smooth != 1:
            mesh.set_sharp_from_angle(angle=math.radians(38))
        mesh.update()
        collection.objects.link(bpy.data.objects.new(name, mesh))


add.materials = {}


def water(points, source):
    """What the dirt needs to know at each corner of an upright face: how far the water has
    run from the upper edge, how far the ends of that edge are, and whether it is a sill."""
    top = max(p[2] for p in points)
    if source is None or top-min(p[2] for p in points) < .02:
        return [9., 9., 9., 0.]*len(points)
    a, b = max(((p, q) for p in points for q in points), key=lambda e: math.dist(e[0][:2], e[1][:2]))
    rise, sill = source
    return [x for p in points for x in (rise+top-p[2], math.dist(p[:2], a[:2]), math.dist(p[:2], b[:2]), float(sill))]


def plants():
    """One mesh per kind of plant, to be placed many times."""
    kinds = {}
    def leaves(parts, r, center, radii, count, size, color):
        for _ in range(count):
            a, z = r.uniform(0, 2*math.pi), r.uniform(-1, 1)
            s, d = math.sqrt(1-z*z), r.uniform(.45, 1.)**.5
            n = s*math.cos(a), s*math.sin(a), z
            bump = 1+.22*math.sin(5*a+3*z)*math.sin(4*z+a)
            c = tuple(center[i]+radii[i]*n[i]*d*bump for i in range(3))
            u = [r.gauss(0, 1) for _ in range(3)]
            v = [r.gauss(0, 1)+.8*n[i] for i in range(3)]
            lu, lv = (math.sqrt(sum(x*x for x in w)) for w in (u, v))
            k = size*r.uniform(.6, 1.3)
            u, v = [x/lu for x in u], [x/lv for x in v]
            # An oval blade, a little folded along its middle.
            fold = [.35*(u[(i+1) % 3]*v[(i+2) % 3]-u[(i+2) % 3]*v[(i+1) % 3]) for i in range(3)]
            for side in (1, -1):
                half = (0, -1), (.27, -.62), (.42, -.05), (.3, .5), (0, 1)
                parts.face(('leaf', color), *(tuple(c[i]+k*(side*s*u[i]+t*v[i]+s*fold[i]) for i in range(3)) for s, t in half[::side]))
    for kind in ('shrub', 'ball', 'loose', 'hedge', 'tree', 'slender', 'conifer', 'golden conifer', 'broad', 'flower', 'pot', 'flower pot', 'tall pot', 'weed'):
        r, parts = chance('plants', kind), Parts()
        if kind == 'shrub':
            for _ in range(7):
                leaves(parts, r, (r.uniform(-.25, .25), r.uniform(-.25, .25), r.uniform(.3, .75)), (.32, .32, .3), 750, .035, '#4f6338')
        elif kind == 'ball':
            leaves(parts, r, (0, 0, .42), (.42, .42, .4), 5200, .026, '#47592f')
        elif kind == 'hedge':
            for _ in range(5):
                leaves(parts, r, (r.uniform(-.1, .1), 0, r.uniform(.35, 1.25)), (.3, .24, .3), 620, .038, '#465a30')
        elif kind == 'loose':
            for _ in range(16):
                a, h = r.uniform(0, 6.3), r.uniform(.6, 1.25)
                tip = r.uniform(.15, .5)
                stem = [(tip*t*math.cos(a), tip*t*math.sin(a), h*t) for t in (0, .5, 1)]
                parts.tube(('bark', '#5d4f3e'), stem, .006, 4)
                for t in (.45, .7, .95):
                    leaves(parts, r, (tip*t*math.cos(a), tip*t*math.sin(a), h*t), (.13, .13, .16), 70, .045, '#5e6f3a')
        elif kind == 'tree':
            parts.tube(('bark', '#6a5c4c'), [(0, 0, 0), (.05, .02, .9), (.02, .1, 1.9), (.1, .06, 2.8)], [.075, .06, .045, .02], 9)
            for _ in range(15):
                a, z = r.uniform(0, 6.3), r.uniform(1.35, 3.2)
                q = .75*(1-abs(z-2.1)/2.2)
                c = q*math.cos(a), q*math.sin(a), z
                parts.tube(('bark', '#6a5c4c'), [(.03, .05, z-.5), c], .013, 5)
                leaves(parts, r, c, (.45, .45, .33), 620, .042, '#43562f')
        elif kind == 'slender':
            # Several thin stems from one root, light leaves only above.
            for _ in range(4):
                a, lean = r.uniform(0, 6.3), r.uniform(.2, .55)
                stem = [(lean*t*t*math.cos(a), lean*t*t*math.sin(a), 3.1*t) for t in (0, .3, .6, .85, 1)]
                parts.tube(('bark', '#8a8071'), stem, [.028, .024, .018, .012, .006], 7)
                for t in (.42, .52, .62, .72, .82, .92, 1.):
                    c = lean*t*t*math.cos(a)+r.uniform(-.22, .22), lean*t*t*math.sin(a)+r.uniform(-.22, .22), 3.1*t
                    leaves(parts, r, c, (.3, .3, .2), 150, .042, '#6f8a45')
        elif kind.endswith('conifer'):
            parts.tube(('bark', '#6a5c4c'), [(0, 0, 0), (0, 0, .5)], .05, 7)
            for k in range(11):
                z = .25+.21*k
                wide = .46*(1-(k/11)**1.7)+.05
                leaves(parts, r, (0, 0, z), (wide, wide, .22), 560, .03, '#4c6340' if kind == 'conifer' else '#84803a')
        elif kind == 'broad':
            parts.tube(('bark', '#5f5346'), [(0, 0, 0), (.06, .03, 1.2), (.0, .1, 2.4), (.12, .04, 4.)], [.13, .11, .08, .03], 10)
            for _ in range(26):
                a, z = r.uniform(0, 6.3), r.uniform(1.9, 4.9)
                q = 1.5*(1-abs(z-3.2)/2.6)
                c = q*math.cos(a), q*math.sin(a), z
                parts.tube(('bark', '#5f5346'), [(.03, .06, z-.9), c], [.035, .012], 5)
                leaves(parts, r, c, (.62, .62, .42), 820, .055, '#3d5030')
        elif kind == 'flower':
            leaves(parts, r, (0, 0, .36), (.36, .36, .34), 2600, .026, '#4d5f33')
            bloom = r.choice(('#b8506a', '#c97a8f', '#d9d2cc'))
            leaves(parts, r, (0, 0, .4), (.38, .38, .35), 260, .035, bloom)
        elif kind.endswith('pot'):
            clay, size = {'pot': ('#7d4f38', .13), 'flower pot': ('#c9c5bb', .15), 'tall pot': ('#4a4a48', .16)}[kind]
            rings = [(size*.72, 0.), (size, size*1.7), (size*1.08, size*1.72), (size*1.08, size*1.95), (size*.9, size*1.95), (size*.9, size*1.7)]
            parts.tube(('ceramic', clay), [(0, 0, h+k*1e-4) for k, (_, h) in enumerate(rings)], [q for q, _ in rings], 18)
            top = size*1.9
            if kind == 'tall pot':
                parts.tube(('bark', '#6a5c4c'), [(0, 0, top), (.03, .01, top+.5), (.0, .02, top+.9)], .012, 5)
                leaves(parts, r, (0, 0, top+.75), (.26, .26, .38), 700, .045, '#52683a')
            else:
                leaves(parts, r, (0, 0, top+.14), (.19, .19, .2), 520, .034, '#5b7040')
                if kind == 'flower pot':
                    leaves(parts, r, (0, 0, top+.2), (.2, .2, .17), 90, .036, '#c4627a')
        else:
            for _ in range(26):
                a, h = r.uniform(0, 6.3), r.uniform(.04, .17)
                b = a+1.57
                x, y = r.uniform(-.04, .04), r.uniform(-.04, .04)
                lean = r.uniform(.2, .9)*h
                parts.face(('leaf', '#6c7a42'), (x-.004*math.cos(b), y-.004*math.sin(b), 0), (x+.004*math.cos(b), y+.004*math.sin(b), 0),
                           (x+lean*math.cos(a), y+lean*math.sin(a), h))
        hidden = bpy.data.collections.new('plant '+kind)
        add(parts, kind, hidden)
        kinds[kind] = hidden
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
            mesh.polygons.foreach_set('use_smooth', [True]*len(mesh.polygons))
            mesh.set_sharp_from_angle(angle=math.radians(38))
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
    kinds = plants()
    for i, (kind, x, y, z, size, turn) in enumerate(props):
        o = bpy.data.objects.new(f'{kind} {i}', None)
        o.instance_type, o.instance_collection = 'COLLECTION', kinds[kind]
        o.location, o.scale, o.rotation_euler = (x, y, z), (size,)*3, (0, 0, turn)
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
