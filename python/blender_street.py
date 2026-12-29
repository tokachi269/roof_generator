# SPDX-License-Identifier: GPL-3.0-or-later
"""Render a road with ordinary houses at eye height.

    blender -b --factory-startup --python python/blender_street.py -- \\
        --output street.png --seed 1 --camera 6 -2.6 2.4 90 2 90

The camera is x, y, height, heading (0 = along +x, positive to the left), pitch and the
horizontal field of view in degrees, as in a street view, so that photos of a similar
road can be put beside it.
"""
import argparse
import math
from pathlib import Path
import sys

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1]/'addon')]
import bmesh
import bpy

from street import chance, materials
from street.parts import Parts, Wall
from street.plan import WIDTH, house_on, lots, openings
from street.roadside import line, poles, road


def add(parts, name, collection):
    made = add.materials
    for smooth in (0, 1, 2):
        vertices, faces, slots, index = [], [], [], []
        for key, (points, polygons) in parts.faces.items():
            if 2*(key[0] in ('car', 'car glass', 'headlamp')) + (key[0] in ('rubber', 'ceramic', 'cloth', 'lace')) != smooth:
                continue
            if key not in made:
                made[key] = materials.make(key)
            start = len(vertices)
            vertices += points
            faces += [tuple(start+i for i in f) for f in polygons]
            index += [len(slots)]*len(polygons)
            slots.append(made[key])
        if not faces:
            continue
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices, [], faces)
        for m in slots:
            mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index', index)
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
            u, v = [x/lu*k*.45 for x in u], [x/lv*k for x in v]
            parts.face(('leaf', color), *(tuple(c[i]+s*u[i]+t*v[i] for i in range(3)) for s, t in ((0, -1), (1, -.1), (0, 1), (-1, -.1))))
    for kind in ('shrub', 'ball', 'loose', 'hedge', 'tree', 'weed'):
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


def build(count, seed, developed, now):
    scene = bpy.context.scene
    for o in tuple(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    places = lots(count, seed)
    length = max(p[0] for place in places if not place.row for p in place.points)
    houses = [house_on(place, developed, now) for place in places]
    copies, props = [], []
    for house in houses:
        own = bpy.data.collections.new(house.place.key)
        scene.collection.children.link(own)
        add(house.parts, house.place.key, own)
        ring, i = house.place.points, house.place.front
        copies.append((own, Wall(ring[i], ring[(i+1) % len(ring)])))
        props += house.props
    wires, _ = poles(length, WIDTH, [h.service for h in houses if not h.place.row], seed)
    base = Parts()
    base.polygon(('soil', 'earth'), ((-300, -300), (400, -300), (400, 300), (-300, 300)), -.06)
    for name, parts in (('road', road(length, WIDTH, openings(houses, length), seed)), ('line', line(length, WIDTH, seed)),
                        ('poles', wires), ('ground', base)):
        add(parts, name, scene.collection)
    _surroundings(copies, length, chance(seed, 'surroundings'), scene.collection)
    kinds = plants()
    for i, (kind, x, y, z, size, turn) in enumerate(props):
        o = bpy.data.objects.new(f'{kind} {i}', None)
        o.instance_type, o.instance_collection = 'COLLECTION', kinds[kind]
        o.location, o.scale, o.rotation_euler = (x, y, z), (size,)*3, (0, 0, turn)
        scene.collection.objects.link(o)
    return houses


def _surroundings(copies, length, r, collection):
    """The same houses again behind the crossings, turned and shuffled."""
    for side in (-1, 1):
        for column in range(5):
            # Rows along the crossing roads; every second row faces the other way.
            x = (length+7 if side > 0 else -7)+side*(column*13.6+5*((column+1)//2))
            y = -75.
            while y < 70:
                own, front = r.choice(copies)
                a = math.atan2(-front.n[1], -front.n[0])
                out = -side if column % 2 == 0 else side
                turn = (0 if out < 0 else math.pi)-a
                o = bpy.data.objects.new('copy', None)
                o.instance_type, o.instance_collection = 'COLLECTION', own
                m = front.point(front.length/2, 0, 0)
                c, s = math.cos(turn), math.sin(turn)
                at = x if out == -side else x+side*13.6
                o.location = at-(c*m[0]-s*m[1]), y+front.length/2-(s*m[0]+c*m[1]), 0
                o.rotation_euler = 0, 0, turn
                collection.objects.link(o)
                y += front.length+.05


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
    parser.add_argument('--houses', type=int, default=6, help='lots in each row')
    parser.add_argument('--seed', type=int, default=1)
    parser.add_argument('--developed', type=int, default=1978)
    parser.add_argument('--now', type=int, default=2025)
    parser.add_argument('--camera', type=float, nargs=6, action='append', metavar=('X', 'Y', 'Z', 'HEADING', 'PITCH', 'VIEW'))
    parser.add_argument('--samples', type=int, default=96)
    parser.add_argument('--size', type=int, nargs=2, default=(1210, 908))
    parser.add_argument('--clouds', type=float, default=.55)
    parser.add_argument('--blend', type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    for row in build(args.houses, args.seed, args.developed, args.now):
        print('house', row.place.key, row.year, row.roof, flush=True)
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
    scene.view_settings.exposure = .5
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
