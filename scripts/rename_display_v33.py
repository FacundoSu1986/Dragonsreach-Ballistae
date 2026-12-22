"""v33: in-game names of the main plugin, without the old "Astra" brand. Idempotent; selected by EDID.

The terms follow the official Spanish strings of the game: the siege engine is a "balista" ("Balista enana",
Dragonborn) and its ammunition a "virote de balista" ("Ballista Bolt"); "ballesta" is the hand crossbow ("Ballesta de
esfera enana"). Whiterun is "Carrera Blanca". Only FULL changes; every other subrecord keeps its bytes.
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts' / 'vendor')]
from parser_esm import Plugin  # noqa: E402
import plugin_names_v33 as N  # noqa: E402

NAMES = {
    'AstraAsedioBallesta': 'Siege Ballista',                         # the player's ballista
    'AstraGuardBallista': "Gunner's Ballista",
    'AstraGuardBallistaBaja': "Gunner's Low Ballista",
    'AstraAsedioProjectile': 'Ballista Bolt',
    'AstraGuardProjectile': 'Ballista Bolt',
    'AstraAsedioNativeBolt': 'Ballista Bolt',
    'AstraGuardAmmo': 'Ballista Bolt',
    'AstraAsedioNativeLauncher': 'Siege Ballista',
    'AstraAsedioBoltChest': 'Steel Bolt Supply',
    'AstraGuardiaNPC': 'Whiterun Gunner',
}


def rename(path):
    data = bytearray(Path(path).read_bytes())
    p = Plugin(str(path))
    out = bytearray(data[:p.inicio_datos])
    changed = []
    # Rebuild every top-level group; only records whose EDID is in NAMES change, and their group sizes follow.
    def rebuild(start, end):
        chunk = bytearray()
        pos = start
        while pos < end:
            kind = bytes(data[pos:pos + 4])
            size, = struct.unpack_from('<I', data, pos + 4)
            if kind == b'GRUP':
                inner = rebuild(pos + 24, pos + size)
                chunk += kind + struct.pack('<I', 24 + len(inner)) + data[pos + 8:pos + 24] + inner
                pos += size
                continue
            raw = bytes(data[pos:pos + 24 + size])
            flags, = struct.unpack_from('<I', raw, 8)
            assert not flags & 0x40000, 'compressed record: not expected in this plugin'
            subs = Plugin.subrecords(raw[24:])
            edid = next((v.rstrip(b'\0').decode('cp1252') for k, v in subs if k == 'EDID'), None)
            if edid in NAMES:
                full = NAMES[edid].encode('cp1252') + b'\0'
                if dict(subs).get('FULL') != full:
                    changed.append(edid)
                body = b''.join(struct.pack('<4sH', k.encode(), len(full if k == 'FULL' else v)) + (full if k == 'FULL' else v)
                                for k, v in subs)
                raw = raw[:4] + struct.pack('<I', len(body)) + raw[8:24] + body
            chunk += raw
            pos += 24 + size
        return chunk
    out += rebuild(p.inicio_datos, len(data))
    Path(path).write_bytes(bytes(out))
    return changed


if __name__ == '__main__':
    print(rename(ROOT / N.MAIN))
