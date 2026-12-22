"""v33: ESL-flag every shipped plugin (they keep their .esp names: "ESPFE"), so the mod uses no full plugin slot.

A light plugin may only create records with object ids 0x800-0xFFF and must not create CELL or WRLD records: new cells
in a light plugin lose their temporary references once another plugin overrides them (known engine behaviour; the
usual workaround is to keep new cells in a full ESP). The main plugin's only cell was the QA test hall, removed by
scripts/remove_test_hall_v33.py together with its NAVI override; now no shipped plugin creates a cell.

python scripts/esl_flag_v33.py          flag (idempotent) and print the result
python scripts/esl_flag_v33.py --check  only verify; exit 1 if a plugin is not flagged or breaks a rule
"""
import hashlib
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts' / 'vendor')]
from parser_esm import Plugin  # noqa: E402
import plugin_names_v33 as N  # noqa: E402

LIGHT = N.SHIPPED
FULL = ()
ESL_FLAG = 0x200


def new_records(path):
    """(type, object id) of every record the plugin creates (file index == number of masters)."""
    p = Plugin(str(path))
    own = sum(1 for s in Plugin.subrecords(p.datos(0)) if s[0] == 'MAST')
    out = []
    for tipo, off, _size, _depth in p.recorrer():
        if tipo in ('GRUP', 'TES4'):
            continue
        fid = p.form_id(off)
        if fid >> 24 == own:
            out.append((tipo, fid & 0xFFFFFF))
    return out


def problems(path):
    found = []
    for tipo, local in new_records(path):
        if not 0x800 <= local <= 0xFFF:
            found.append(f'{tipo} {local:06X} outside 0x800-0xFFF')
        if tipo in ('CELL', 'WRLD'):
            found.append(f'new {tipo} {local:06X}')
    return found


def flags(path):
    return struct.unpack_from('<I', path.read_bytes(), 8)[0]


def main(check):
    ok = True
    for rel in LIGHT:
        path = ROOT / rel
        issues = problems(path)
        if issues:
            print(f'{rel}: CANNOT be light: {issues}')
            ok = False
            continue
        before = flags(path)
        if not before & ESL_FLAG:
            if check:
                print(f'{rel}: not ESL-flagged')
                ok = False
                continue
            data = bytearray(path.read_bytes())
            struct.pack_into('<I', data, 8, before | ESL_FLAG)
            path.write_bytes(bytes(data))
        print(f'{rel}: ESL flags=0x{flags(path):X} sha256={hashlib.sha256(path.read_bytes()).hexdigest()[:16]}')
    for rel in FULL:
        path = ROOT / rel
        if flags(path) & ESL_FLAG:
            print(f'{rel}: must stay a full plugin (it creates a cell)')
            ok = False
        else:
            print(f'{rel}: full plugin, as intended ({len(problems(path))} light-rule exceptions: {problems(path)[:2]})')
    return ok


if __name__ == '__main__':
    sys.exit(0 if main('--check' in sys.argv) else 1)
