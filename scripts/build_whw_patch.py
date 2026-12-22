"""Compatibility patch for "Whiterun Has Walls" 1.2.10 (Nexus 101603): DragonsreachBallistae_WHW_Patch.esp.

    python scripts/build_whw_patch.py [--out DIR]

WHW removes the wooden scaffold guard towers the two wall bastions hang from and replaces the wall and gate meshes
with taller, deeper stone ones (same meshes in its BOS and replacer options, parallax or not). Measured offline from
the WHW 1.2.10 archive (meshes + plugins, every combination of its optional "Higher Walls" and "City Exterior" files;
neither touches these spots, so one patch serves all of them):

* every post moves straight out (-y) until its platform mesh sits in the new wall face as deep as it sits in the
  vanilla wall (the vanilla contact is the designed support of the braces): east 30 u (depth 170 / vanilla 172),
  west 80 u (53 / 51), gate 130 u (70 and 100 u still looked sunk in game, reports 2026-10-21). Heights are unchanged: raising the gate onto the taller WHW gatehouse
  left its braces hanging in the air (in-game report 2026-10-20), and so did the west bastion moved 150 u.

History: the first build (375 / 380 / +518) transposed the reference rotation (WHW pieces turned 90/270 were mirrored)
and tested mesh vertices only; both are fixed: rotation as reports/angle_convention.json, clearances measured on the
sampled triangle surfaces of our meshes against the wall faces (in-game reports 2026-10-20).

Only the DATA (position) of our own persistent references changes; it is an ESL-flagged override plugin with no new
records. Masters keep the Whiterun-towers master order so its FormIDs and script properties need no remapping.
"""
import argparse
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
import escritor_plugin as W  # noqa: E402
import patch_plugin_v12 as P  # noqa: E402
from parser_esm import Plugin  # noqa: E402
import plugin_names_v33 as N  # noqa: E402

PLUGIN = 'DragonsreachBallistae_WHW_Patch.esp'
WHW = 'Whiterun Has Walls.esp'
# towers plugin masters (indices kept) + towers itself (4) + outposts (5) + WHW (6)
MASTERS = ['Skyrim.esm', 'Update.esm', 'Dawnguard.esm', Path(N.MAIN).name, Path(N.TOWERS).name, Path(N.OUTPOSTS).name, WHW]
TOWERS_INDEX, OUTPOSTS_INDEX = 4, 5
SHIFT = {   # local FormID -> (dx, dy, dz)
    **{0xB70 + i: (0.0, -30.0, 0.0) for i in range(5)},        # east: gun, guard, post, wait, platform
    **{0xB80 + i: (0.0, -80.0, 0.0) for i in range(5)},        # west
    0xBA0: (0.0, -130.0, 0.0), 0xBA1: (0.0, -130.0, 0.0),       # gate gun and platform, original height
}
# platform bases pointed at the WHW meshes (scripts/build_whw_meshes.py: lower braces lengthened to the wall)
MODELS = {
    (TOWERS_INDEX, 0xB61): (r'AstraAsedio\WHW\voladizo_oeste.nif', None),
    (OUTPOSTS_INDEX, 0x801): (r'AstraAsedio\WHW\puesto_puerta.nif', 340),   # OBND rear grows with the braces
}


def remodel(raw, model, obnd_rear, remap=None):
    flags, fid = struct.unpack_from('<II', raw, 8)
    body = b''
    for k, v in Plugin.subrecords(raw[24:]):
        if k == 'MODL':
            v = model.encode('cp1252') + b'\0'
        if k == 'OBND' and obnd_rear is not None:
            b = list(struct.unpack('<6h', v))
            b[4] = max(b[4], obnd_rear)
            v = struct.pack('<6h', *b)
        body += struct.pack('<4sH', k.encode(), len(v)) + v
    fid = remap(fid) if remap else fid
    return raw[:4] + struct.pack('<I', len(body)) + struct.pack('<II', flags, fid) + raw[16:24] + body


def moved(raw, shift, remap=None):
    """The record with its DATA position shifted; `remap` rewrites the plugin index of FormID and NAME."""
    kind = raw[:4]
    flags, fid = struct.unpack_from('<II', raw, 8)
    subs = Plugin.subrecords(raw[24:])
    body = b''
    for k, v in subs:
        if k == 'DATA':
            x = list(struct.unpack('<6f', v))
            x[0] += shift[0]
            x[1] += shift[1]
            x[2] += shift[2]
            v = struct.pack('<6f', *x)
        if k == 'NAME' and remap:
            v = struct.pack('<I', remap(struct.unpack('<I', v)[0]))
        body += struct.pack('<4sH', k.encode(), len(v)) + v
    fid = remap(fid) if remap else fid
    return kind + struct.pack('<I', len(body)) + struct.pack('<I', flags) + struct.pack('<I', fid) + raw[16:24] + body


def build(out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    towers = P.record_map(Plugin(str(ROOT / N.TOWERS)))
    outposts = P.record_map(Plugin(str(ROOT / N.OUTPOSTS)))
    refs = []
    for local, shift in SHIFT.items():
        if local in (0xBA0, 0xBA1):
            raw = outposts[0x01000000 | local]
            refs.append(moved(raw, shift, lambda f: (OUTPOSTS_INDEX << 24 | f & 0xFFFFFF) if f >> 24 == 1 else f))
        else:
            refs.append(moved(towers[TOWERS_INDEX << 24 | local], shift))
    for r in refs:
        assert not struct.unpack_from('<I', r, 8)[0] & 0x800, 'a disabled reference was selected'
    outremap = lambda f: (OUTPOSTS_INDEX << 24 | f & 0xFFFFFF) if f >> 24 == 1 else f
    stats = [remodel(towers[TOWERS_INDEX << 24 | 0xB61], *MODELS[(TOWERS_INDEX, 0xB61)]),
             remodel(outposts[0x01000801], *MODELS[(OUTPOSTS_INDEX, 0x801)], remap=outremap)]
    for r in stats:
        assert r[:4] == b'STAT', r[:4]
    wrld = towers[0x0000003C]
    cell = towers[0x00000D74]
    persistent = W.grupo(struct.pack('<I', 0xD74), refs, 8)
    children = W.grupo(struct.pack('<I', 0xD74), [persistent], 6)
    world = W.grupo(struct.pack('<I', 0x3C), [cell, children], 1)
    path = out_dir / PLUGIN
    W.escribir(str(path), MASTERS, [W.grupo('STAT', stats), W.grupo('WRLD', [wrld, world])], [], autor='FacundoSu1986', esl=True,
               descripcion='Dragonsreach Ballistae: compatibility patch for Whiterun Has Walls')
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=str(ROOT / 'addons/WHWPatch'))
    path = build(ap.parse_args().out)
    print(path, path.stat().st_size)


if __name__ == '__main__':
    main()
