"""v31 bastions of the Whiterun gate towers: Blender export of own meshes + Havok collision (run with Blender 4.4).

    blender -b --python scripts/build_platforms_v31.py -- [--out DIR] [--sides este oeste] [--no-source]

Geometry comes from platforms_v31_geometry.build(); shaders reference the three vanilla stockade textures
(donor recipes are read from vanilla NIFs, no vanilla mesh is kept). Collision is exact: one solid per
walkable slab / rail run / beam (boxes, oriented boxes and polygon prisms), exported as bhkCompressedMeshShape.

The vanilla shields and banners are added afterwards by decorate_platforms_v31.py with nifly.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
import bpy
import bmesh
import addon_utils
import build_assets as A
import build_tower_v12 as T
import platforms_v31_geometry as G


def argv_after_dashes():
    return sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []


def donor_materials():
    """The stockade shader recipes (wood bark, planks, end grain / iron plate) as Blender materials."""
    mats = {}
    for key, (path, suffix) in T.STOCKADE.items():
        A.clear()
        before = set(bpy.data.materials)
        bpy.context.view_layer.objects.active = None
        bpy.ops.import_scene.pynifly(filepath=str(Path(A.CFG['extracted']) / 'meshes' / path), blender_xf=False,
                                     import_animations=False, import_collisions=False, create_bones=False)
        fresh = sorted(set(bpy.data.materials) - before, key=lambda m: m.name)
        matches = [m for m in fresh if m.get('BSShaderTextureSet_Diffuse', '').lower().endswith(suffix)]
        if not matches:
            raise RuntimeError('Donor missing ' + key)
        m = matches[0].copy()
        m.name = 'Astra_Vanilla_' + key
        m.use_fake_user = True
        for k in ('NiAlphaProperty_flags', 'NiAlphaProperty_threshold'):
            if k in m:
                del m[k]
        for node in m.node_tree.nodes:
            if 'Alpha Property' in node.inputs:
                for link in list(node.inputs['Alpha Property'].links):
                    m.node_tree.links.remove(link)
        mats[key] = m
    A.clear()
    for mesh in [me for me in bpy.data.meshes if me.users == 0]:
        bpy.data.meshes.remove(mesh)
    return mats


def solids_to_mesh(name, solids):
    """Closed solids -> one triangulated Blender mesh with outward normals (the Havok source)."""
    verts, faces = [], []

    def add(points, quads):
        base = len(verts)
        verts.extend(points)
        faces.extend(tuple(base + i for i in q) for q in quads)

    cube = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    for s in solids:
        if s['t'] == 'box':
            lo, hi = s['lo'], s['hi']
            add([(lo[0], lo[1], lo[2]), (hi[0], lo[1], lo[2]), (hi[0], hi[1], lo[2]), (lo[0], hi[1], lo[2]),
                 (lo[0], lo[1], hi[2]), (hi[0], lo[1], hi[2]), (hi[0], hi[1], hi[2]), (lo[0], hi[1], hi[2])], cube)
        elif s['t'] == 'obb':
            c, (ax, ay, az), (hx, hy, hz) = s['c'], s['ax'], s['h']
            pts = []
            for sz in (-1, 1):
                for sy, sx in ((-1, -1), (-1, 1), (1, 1), (1, -1)):
                    pts.append(tuple(c[i] + ax[i] * sx * hx + ay[i] * sy * hy + az[i] * sz * hz for i in range(3)))
            add(pts, cube)
        elif s['t'] == 'prism':
            poly = s['poly']
            # drop a closing duplicate point; keep the polygon convex-ordered
            if poly[0] == poly[-1]:
                poly = poly[:-1]
            n = len(poly)
            pts = [(x, y, s['z0']) for x, y in poly] + [(x, y, s['z1']) for x, y in poly]
            quads = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
            for i in range(n):
                j = (i + 1) % n
                quads.append((i, j, n + j, n + i))
            add(pts, quads)
        else:
            raise ValueError(s['t'])
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def add_collision(root, mesh):
    """Same properties as build_assets.add_collision (static wood, fixed)."""
    o = bpy.data.objects.new('bhkCompressedMeshShape', mesh)
    bpy.context.scene.collection.objects.link(o)
    o['pynCollisionFlags'] = 'ACTIVE | SYNC_ON_UPDATE'
    o['pynCollisionBlockname'] = 'bhkCollisionObject'
    o['bhkMaterial'] = 'WOOD'
    o['motionSystem'] = 'FIXED'
    o['qualityType'] = 'FIXED'
    o['collisionFilter_layer'] = 'STATIC'
    o['collisionFilterCopy_layer'] = 'STATIC'
    o['bhkRadius'] = .005
    o['penetrationDepth'] = .1
    A.select([o])
    bpy.ops.rigidbody.object_add()
    o.rigid_body.mass = 0
    o.rigid_body.type = 'PASSIVE'
    o.rigid_body.collision_shape = 'MESH'
    o.rigid_body.friction = .7
    o.hide_render = True
    root.constraints.new('COPY_TRANSFORMS').target = o
    return o


def main():
    args = argv_after_dashes()
    out_dir = ROOT / 'addons/WhiterunTorres/meshes/AstraAsedio'
    sides = ['este', 'oeste']
    save_source = True
    i = 0
    while i < len(args):
        if args[i] == '--out':
            out_dir = Path(args[i + 1]); i += 2
        elif args[i] == '--sides':
            sides = []
            i += 1
            while i < len(args) and not args[i].startswith('--'):
                sides.append(args[i]); i += 1
        elif args[i] == '--no-source':
            save_source = False; i += 1
        else:
            i += 1
    out_dir.mkdir(parents=True, exist_ok=True)
    addon_utils.enable('io_scene_nifly', default_set=True)
    cfg = json.loads((ROOT / 'config.json').read_text())
    mats = donor_materials()
    report = []
    for name in sides:
        A.clear()
        site, parts, solids, decor, stats = G.build(name, cfg)
        root = A.empty('AstraVoladizo_' + name)
        objects = [T.merge_own(parts, key, 'Astra_' + name + '_' + key, mats[key], root) for key in mats]
        col = add_collision(root, solids_to_mesh('Astra_collision', solids))
        flags = A.empty('BSXFlags:' + name, root)
        flags['BSXFlags_Name'] = 'BSX'
        flags['BSXFlags_Value'] = 'HAVOC | COMPLEX'
        target = out_dir / ('voladizo_' + name + '.nif')
        A.select(objects + [root, col, flags], root)
        bpy.ops.export_scene.pynifly(filepath=str(target), target_game='SKYRIMSE', blender_xf=False, intuit_defaults=False,
                                     export_animations=False, preserve_hierarchy=True, export_modifiers=False, export_colors=True)
        entry = {'name': name, 'nif': str(target), 'sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'stats': stats,
                 'decor': decor, 'solids': len(solids)}
        if save_source:
            source = ROOT / 'source' / ('Voladizo_v31_' + name + '.blend')
            bpy.ops.wm.save_as_mainfile(filepath=str(source))
            entry['source'] = str(source.relative_to(ROOT))
        report.append(entry)
        print('PLATFORM_V31_EXPORTED', name, stats['parts'], stats['faces'], len(solids), target.stat().st_size, flush=True)
    (out_dir / 'platforms_v31_build.json').write_text(json.dumps({'sites': report, 'engine_verified': False}, indent=2, default=list))


if __name__ == '__main__':
    main()
