"""v33: AstraAsedio_Puestos.esp -- the gate cap of Whiterun and three bandit-camp posts, as a separate plugin.

    python scripts/build_puestos_v33_esp.py [--out DIR]

Records (all new, local FormIDs in the plugin's own space; master: Skyrim.esm only):
  STAT 0x800 AstraPuestoCampo    -> AstraAsedio\\puesto_campo.nif   (build_platforms_v33.py)
  STAT 0x801 AstraPuestoPuerta   -> AstraAsedio\\puesto_puerta.nif
  ACTI 0x802 AstraPuestoBallestaGuardia -> AstraAsedio\\ballesta_guardia.nif (the v32 NIF in the main mod)
  ACTI 0x803 AstraPuestoBallestaBandido -> AstraAsedio\\ballesta_bandido.nif (same gun, bandit operator)
  REFR  guns 0xBA0 (gate) / 0xBB0 / 0xBC0 / 0xBD0 (camps), platforms 0xBA1 / 0xBB1 / 0xBC1 / 0xBD1,
        in the persistent children of the Tamriel persistent cell (0xD74), like the tower references.

The gun FormIDs are the ones of native/include/Astra/GuardPolicy.h (GuardPosts); the DLL looks them up in
GuardStationPlugin of each entry. No script is attached: posts are driven by the DLL alone.
"""
import argparse
import math
import shutil
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
import escritor_plugin as W
import patch_plugin_v12 as P
from parser_esm import Plugin
import plugin_names_v33 as N

# v33 rename (Dragonsreach Ballistae): names come from scripts/plugin_names_v33.py.
PLUGIN = Path(N.OUTPOSTS).name
TOWERS = ROOT / N.TOWERS
MAIN = ROOT / N.MAIN
OWN = 0x01000000            # master list: Skyrim.esm = 00, this plugin = 01
PERSISTENT = 0x400
WHITERUN = (16096.0, -8000.0)

# (name, kind, gun x, y, ground / arch-top z, deck height over it)
# gate: arch WRWallGateTarTrap01 at (16096,-8000,-4480) rz 180, flat top (local z 512) over world x 15918..16558; the
# gun sits 60 u in front of the wall's outer face (y -8148). Camps: clear spots found by scripts/... (ground ~ +-150 u).
SITES = [
    ('Puerta', 'puerta', 0xBA0, 16238.0, -8208.0, -3968.0, 20.0, 0.0),
    ('WhiteRiverWatch', 'campo', 0xBB0, 41115.0, -14988.0, -2128.0, 260.0, None),
    ('HaltedStreamCamp', 'campo', 0xBC0, 15857.0, 18748.0, -4607.0, 260.0, None),
    ('SilentMoonsCamp', 'campo', 0xBD0, 1660.97, 14189.58, -5757.51, 260.0, math.radians(-2.51)),   # v33.2: spot chosen by the user in game (player.setpos; terrain z -5758 agrees), firing along its heading 177.49
]


def facing_whiterun(x, y):
    """REFR rz that makes the platform's local -y (the line of fire) point at Whiterun."""
    ux, uy = WHITERUN[0] - x, WHITERUN[1] - y
    n = math.hypot(ux, uy)
    return math.atan2(-ux / n, -uy / n)


def data(x, y, z, rz):
    return W.sub('DATA', struct.pack('<6f', x, y, z, 0.0, 0.0, rz))


def build(out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    towers = P.record_map(Plugin(str(TOWERS)))
    main = P.record_map(Plugin(str(MAIN)))
    wrld = towers[0x0000003C]
    cell = towers[0x00000D74]
    stat_t = dict(Plugin.subrecords(towers[0x04000B60][24:]))
    acti_t = dict(Plugin.subrecords(main[0x03000B04][24:]))

    import json
    report = json.loads((ROOT / 'build/platforms_v33/platforms_v33_build.json').read_text())
    stats = {s['name']: s['stats'] for s in report['sites']}

    def obnd(st):
        lo = [int(math.floor(v)) - 4 for v in st['min']]
        hi = [int(math.ceil(v)) + 4 for v in st['max']]
        return W.sub('OBND', struct.pack('<6h', *lo, *hi))

    ids = {'campo': 0x800, 'puerta': 0x801, 'guardia': 0x802, 'bandido': 0x803}
    stat = []
    for kind in ('campo', 'puerta'):
        stat.append(W.record('STAT', OWN | ids[kind], [
            W.sub('EDID', W.zstr('AstraPuesto' + kind.capitalize())), obnd(stats[kind]),
            W.sub('MODL', W.zstr('AstraAsedio\\puesto_%s.nif' % kind)), W.sub('MODT', stat_t['MODT']), W.sub('DNAM', stat_t['DNAM'])]))
    acti = []
    for name, model in (('guardia', 'ballesta_guardia'), ('bandido', 'ballesta_bandido')):
        acti.append(W.record('ACTI', OWN | ids[name], [
            W.sub('EDID', W.zstr('AstraPuestoBallesta' + name.capitalize())), W.sub('OBND', acti_t['OBND']),
            # 1.0.0: in-game text in English (scripts/translate_ingame_en_v33.py).
            W.sub('FULL', W.zstr('Guard Ballista' if name == 'guardia' else 'Bandit Ballista')),
            W.sub('MODL', W.zstr('AstraAsedio\\%s.nif' % model)), W.sub('MODT', acti_t['MODT']), W.sub('FNAM', acti_t['FNAM'])]))

    refs, placed = [], []
    for name, kind, gun, x, y, z, deck, rz in SITES:
        rz = facing_whiterun(x, y) if rz is None else rz
        base_platform = ids[kind]
        base_gun = ids['guardia'] if kind == 'puerta' else ids['bandido']
        refs.append(W.record('REFR', OWN | (gun + 1), [
            W.sub('EDID', W.zstr('AstraPuesto%sPlataforma' % name)), W.sub('NAME', struct.pack('<I', OWN | base_platform)),
            data(x, y, z, rz)], banderas=PERSISTENT))
        refs.append(W.record('REFR', OWN | gun, [
            W.sub('EDID', W.zstr('AstraPuesto%sBallesta' % name)), W.sub('NAME', struct.pack('<I', OWN | base_gun)),
            data(x, y, z + deck, rz)], banderas=PERSISTENT))
        placed.append({'name': name, 'kind': kind, 'gun': hex(gun), 'x': x, 'y': y, 'z': z, 'deck': deck, 'rz_deg': round(math.degrees(rz), 1)})

    persistent = W.grupo(struct.pack('<I', 0xD74), refs, 8)
    children = W.grupo(struct.pack('<I', 0xD74), [persistent], 6)
    world = W.grupo(struct.pack('<I', 0x3C), [cell, children], 1)
    groups = [W.grupo('ACTI', acti), W.grupo('STAT', stat), W.grupo('WRLD', [wrld, world])]
    new_ids = [OWN | v for v in ids.values()] + [OWN | g | k for _, _, g, *_ in SITES for k in (0, 1)]
    path = out_dir / PLUGIN
    # v33 ESL: a light plugin ("ESPFE", keeps its .esp name). It creates no CELL/WRLD, only places objects in the
    # existing persistent cell; escribir() checks every new id is within 0x800-0xFFF (scripts/esl_flag_v33.py).
    W.escribir(str(path), ['Skyrim.esm'], groups, new_ids, autor='FacundoSu1986', esl=True,
               descripcion='Dragonsreach Ballistae: Whiterun gate post and three bandit camps')
    return path, placed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(ROOT / 'addons/Puestos'))
    a = ap.parse_args()
    out = Path(a.out)
    path, placed = build(out)
    meshes = out / 'meshes/AstraAsedio'
    meshes.mkdir(parents=True, exist_ok=True)
    for src, dst in (('build/platforms_v33/puesto_campo.nif', 'puesto_campo.nif'),
                     ('build/platforms_v33/puesto_puerta.nif', 'puesto_puerta.nif'),
                     ('build/platforms_v33/ballesta_bandido.nif', 'ballesta_bandido.nif')):
        shutil.copyfile(ROOT / src, meshes / dst)
    print(path, path.stat().st_size)
    for p in placed:
        print(' ', p)


if __name__ == '__main__':
    main()
