"""v31: object bounds (OBND) of the two bastion STATs follow the new meshes.

The v15 platforms fitted OBND (-280,-740,-335, 280,30,130). The v31 bastions are taller (the finials with their
crossed horns top out at z=+275 u, the banners hang to +204) and 28 u wider (rim 308), so the engine's idea of the
object's size has to follow, or occlusion / fade decisions are taken with a box that no longer contains the model.
build_voladizos_v31.py checks that every vertex of the final NIFs lies inside this box.

Only the OBND subrecord of 0x04000B60 (este) and 0x04000B61 (oeste) changes; the script proves it (same record
set, same order, same bytes everywhere else) like patch_legacy_edids_v29.py did for the EDIDs.

    python scripts/patch_voladizo_bounds_v31.py
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts/vendor')]
from parser_esm import Plugin
import patch_plugin_v12 as P

CITY = ROOT / 'addons/WhiterunTorres/AstraAsedio_WhiterunTorres.esp'
REPORT = ROOT / 'reports/voladizo_bounds_v31.json'
STATS = {0x04000B60: 'este', 0x04000B61: 'oeste'}
OLD = (-280, -740, -335, 280, 30, 130)
NEW = (-312, -740, -335, 312, 30, 280)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rebuild(path, changes):
    p = Plugin(path)
    groups = []
    cursor = p.inicio_datos
    while cursor < len(p.d):
        size = struct.unpack_from('<I', p.d, cursor + 4)[0]
        groups.append(P.transform_groups(p.d[cursor:cursor + size], changes, set(), {}))
        cursor += size
    assert cursor == len(p.d)
    path.write_bytes(p.d[:p.inicio_datos] + b''.join(groups))


def main(city=CITY, report_path=REPORT):
    """Patch `city` in place (default: the published city plugin) and prove nothing but the two OBNDs moved."""
    city = Path(city)
    before = Plugin(city)
    before_bytes = city.read_bytes()
    before_map = P.record_map(before)
    before_order = [before.form_id(o) for t, o, n, d in before.recorrer() if t != 'GRUP']

    changes, report = {}, {}
    for fid, side in STATS.items():
        raw = before_map[fid]
        subs = dict(Plugin.subrecords(raw[24:]))
        current = struct.unpack('<6h', subs['OBND'])
        if current == NEW:
            report[side] = {'obnd': list(current), 'status': 'already patched'}
            continue
        assert current == OLD, (side, current)
        changes[fid] = P.modify_subs(raw, {'OBND': struct.pack('<6h', *NEW)})
        report[side] = {'old': list(OLD), 'new': list(NEW), 'status': 'patched'}
    if changes:
        rebuild(city, changes)

    after = Plugin(city)
    after_map = P.record_map(after)
    after_order = [after.form_id(o) for t, o, n, d in after.recorrer() if t != 'GRUP']
    assert set(after_map) == set(before_map) and after_order == before_order
    assert after.d[:24] == before_bytes[:24], 'the TES4 header changed'
    for fid, raw in after_map.items():
        if fid in changes:
            old_raw = before_map[fid]
            assert old_raw[:4] == raw[:4] and old_raw[8:16] == raw[8:16], 'signature, flags or FormID changed'
            old_subs = list(Plugin.subrecords(old_raw[24:]))
            new_subs = list(Plugin.subrecords(raw[24:]))
            assert [k for k, _ in old_subs] == [k for k, _ in new_subs]
            for (k, a), (_, b) in zip(old_subs, new_subs):
                assert (a == b) == (k != 'OBND'), (hex(fid), k)
        else:
            assert raw == before_map[fid], hex(fid)
    for fid, side in STATS.items():
        got = struct.unpack('<6h', dict(Plugin.subrecords(after_map[fid][24:]))['OBND'])
        assert got == NEW, (side, got)
    if not changes:                      # already in the target state: keep the report of the run that did the work
        print('VOLADIZO_BOUNDS_V31 already patched', report)
        return report
    try:
        shown = str(city.resolve().relative_to(ROOT))
    except ValueError:
        shown = str(city)
    Path(report_path).write_text(json.dumps({'plugin': shown, 'sha256_before': hashlib.sha256(before_bytes).hexdigest(),
                                             'sha256_after': sha(city), 'stats': report, 'only_obnd_changed': True}, indent=2) + '\n')
    print('VOLADIZO_BOUNDS_V31', report)
    return report


if __name__ == '__main__':
    main()
