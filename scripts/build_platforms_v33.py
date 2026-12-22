"""v33 platforms (bandit-camp lookout, Whiterun gate cap): Blender export, same recipe as build_platforms_v31.

    blender -b --python scripts/build_platforms_v33.py -- [--out DIR] [--sites campo puerta] [--no-source]

Own meshes on the vanilla stockade textures + exact Havok collision (bhkCompressedMeshShape). No decor pass.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
import bpy
import addon_utils
import build_assets as A
import build_tower_v12 as T
import build_platforms_v31 as P
import platforms_v33_geometry as G


def main():
    args = P.argv_after_dashes()
    out_dir = ROOT / 'build/platforms_v33'
    sites = list(G.SITES)
    save_source = True
    i = 0
    while i < len(args):
        if args[i] == '--out':
            out_dir = Path(args[i + 1]); i += 2
        elif args[i] == '--sites':
            sites = []
            i += 1
            while i < len(args) and not args[i].startswith('--'):
                sites.append(args[i]); i += 1
        elif args[i] == '--no-source':
            save_source = False; i += 1
        else:
            i += 1
    out_dir.mkdir(parents=True, exist_ok=True)
    addon_utils.enable('io_scene_nifly', default_set=True)
    cfg = json.loads((ROOT / 'config.json').read_text())
    mats = P.donor_materials()
    report = []
    for name in sites:
        A.clear()
        site, parts, solids, decor, stats = G.build(name, cfg)
        root = A.empty('AstraPuesto_' + name)
        objects = [T.merge_own(parts, key, 'Astra_' + name + '_' + key, mats[key], root) for key in mats]
        col = P.add_collision(root, P.solids_to_mesh('Astra_collision', solids))
        flags = A.empty('BSXFlags:' + name, root)
        flags['BSXFlags_Name'] = 'BSX'
        flags['BSXFlags_Value'] = 'HAVOC | COMPLEX'
        target = out_dir / ('puesto_' + name + '.nif')
        A.select(objects + [root, col, flags], root)
        bpy.ops.export_scene.pynifly(filepath=str(target), target_game='SKYRIMSE', blender_xf=False, intuit_defaults=False,
                                     export_animations=False, preserve_hierarchy=True, export_modifiers=False, export_colors=True)
        entry = {'name': name, 'nif': str(target), 'sha256': hashlib.sha256(target.read_bytes()).hexdigest(), 'stats': stats,
                 'solids': len(solids)}
        if save_source:
            source = ROOT / 'source' / ('Puesto_v33_' + name + '.blend')
            bpy.ops.wm.save_as_mainfile(filepath=str(source))
            entry['source'] = str(source.relative_to(ROOT))
        report.append(entry)
        print('PLATFORM_V33_EXPORTED', name, stats['parts'], stats['faces'], len(solids), target.stat().st_size, flush=True)
    (out_dir / 'platforms_v33_build.json').write_text(json.dumps({'sites': report, 'engine_verified': False}, indent=2, default=list))


if __name__ == '__main__':
    main()
