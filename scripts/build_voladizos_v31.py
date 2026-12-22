"""v31 bastions: the whole chain in one command (Blender build -> vanilla decor -> checks -> install).

    python scripts/build_voladizos_v31.py [--install]

1. blender -b scripts/build_platforms_v31.py        own geometry + Havok  -> build/voladizos_v31/voladizo_*.nif
2. scripts/decorate_platforms_v31.py                 shields, banners, braziers, barrels (nifly)
3. scripts/verify_firing_envelope_v31.py             nothing in the +-60 / -30..+30 sector (collision solids)
   scripts/verify_gun_sweep_v31.py                   the whole turning gun (guard, support, bow) clears every solid
4. bounds check                                      every vertex inside the STAT OBND the ESP will carry
5. --install: copy the NIFs into addons/WhiterunTorres/meshes/AstraAsedio/, run patch_voladizo_bounds_v31.py and
   keep the Blender sources in source/Voladizo_v31_*.blend (without --install nothing in the repo is touched)

Blender 4.4 with PyNifly and the extracted vanilla meshes (config.json -> extracted) are required.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
import patch_voladizo_bounds_v31 as PB
BLENDER = Path(r'C:\Program Files\Blender Foundation\Blender 4.4\blender.exe')
OUT = ROOT / 'build/voladizos_v31'            # raw Blender export (own geometry + Havok)
FINAL = OUT / 'final'                         # same NIFs plus the vanilla decor shapes
DEST = ROOT / 'addons/WhiterunTorres/meshes/AstraAsedio'
OBND = PB.NEW                                 # what patch_voladizo_bounds_v31.py writes into both STATs


def nif_bounds(path):
    import numpy as np
    import build_operador_malla as BO
    sys.path.insert(0, str(BO.ADDON))
    from pyn.pynifly import NifFile
    n = NifFile(str(path))
    lo = np.array([1e9] * 3)
    hi = np.array([-1e9] * 3)
    for s in n.shapes:
        v = np.array(s.verts, float)
        G = BO.M(s.global_transform)
        w = (G[:3, :3] @ v.T).T + G[:3, 3]
        lo = np.minimum(lo, w.min(0))
        hi = np.maximum(hi, w.max(0))
    return lo, hi, len(n.shapes)


def main():
    install = '--install' in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    FINAL.mkdir(parents=True, exist_ok=True)
    print('== 1) Blender build', flush=True)
    blender_args = ['--out', str(OUT)] + ([] if install else ['--no-source'])      # source/*.blend only on --install
    subprocess.run([str(BLENDER), '-b', '--python', str(ROOT / 'scripts/build_platforms_v31.py'), '--'] + blender_args,
                   check=True, cwd=ROOT)
    print('== 2) decor', flush=True)
    for side in ('este', 'oeste'):
        src = OUT / ('voladizo_%s.nif' % side)
        subprocess.run([sys.executable, str(ROOT / 'scripts/decorate_platforms_v31.py'), str(src), side,
                        '--out', str(FINAL / ('voladizo_%s.nif' % side))], check=True, cwd=ROOT)
    print('== 3) firing envelope (bore + bolt) and turning-gun sweep (guard, support, bow)', flush=True)
    subprocess.run([sys.executable, str(ROOT / 'scripts/verify_firing_envelope_v31.py')], check=True, cwd=ROOT)
    subprocess.run([sys.executable, str(ROOT / 'scripts/verify_gun_sweep_v31.py')], check=True, cwd=ROOT)
    print('== 4) bounds', flush=True)
    for side in ('este', 'oeste'):
        lo, hi, shapes = nif_bounds(FINAL / ('voladizo_%s.nif' % side))
        ok = all(OBND[i] <= lo[i] for i in range(3)) and all(hi[i] <= OBND[i + 3] for i in range(3))
        print('  %-6s shapes=%d lo=%s hi=%s inside OBND=%s' % (side, shapes, [round(float(x), 1) for x in lo],
                                                           [round(float(x), 1) for x in hi], ok))
        if not ok:
            raise SystemExit('geometry leaves the STAT bounds: raise NEW in patch_voladizo_bounds_v31.py')
    if install:
        print('== 5) install', flush=True)
        for side in ('este', 'oeste'):
            shutil.copyfile(FINAL / ('voladizo_%s.nif' % side), DEST / ('voladizo_%s.nif' % side))
        subprocess.run([sys.executable, str(ROOT / 'scripts/patch_voladizo_bounds_v31.py')], check=True, cwd=ROOT)
    print('VOLADIZOS_V31_OK')


if __name__ == '__main__':
    main()
