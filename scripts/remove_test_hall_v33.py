"""v33: drop the QA test hall from the main plugin so it can be a light plugin.

The main plugin carried two top-level groups that existed only for the in-game test room:
  * CELL: the interior AstraAsedioTest ("Sala de pruebas de asedio Astra", coc AstraAsedioTest) with 42 references,
    one actor and its navmesh;
  * NAVI: an override of the game-wide navmesh info map (0x12FB4) that only registered that navmesh. Overriding NAVI
    replaces the whole map seen by the game, a classic source of navmesh conflicts with other mods.
Nothing else points at them (scripts, DLL, quest aliases and the four add-ons were scanned). Every other byte is kept;
HEDR's record count (records + groups, TES4 excluded) is recomputed.

python scripts/remove_test_hall_v33.py <plugin.esp>   (idempotent)
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts' / 'vendor'))
from parser_esm import Plugin  # noqa: E402

TEST_CELL = 0x03000807
NAVI = 0x00012FB4


def plan(path):
    """Top-level groups as (label, start, end, ids inside, entries inside incl. nested groups)."""
    p = Plugin(str(path))
    tops = []
    for tipo, off, size, depth in p.recorrer():
        if tipo == 'GRUP' and depth == 0:
            tops.append([p.d[off + 8:off + 12], off, off + 24 + size, set(), 1])
        elif tops and tipo != 'TES4' and tops[-1][1] < off < tops[-1][2]:
            tops[-1][4] += 1
            if tipo != 'GRUP':
                tops[-1][3].add(p.form_id(off))
    return p, tops


def main(path):
    path = Path(path)
    p, tops = plan(path)
    drop = []
    for label, start, end, ids, entries in tops:
        if label == b'CELL':
            assert TEST_CELL in ids and all(i >> 24 == 3 for i in ids), 'the CELL group holds more than the test hall'
            drop.append((start, end, entries, label))
        elif label == b'NAVI':
            assert ids == {NAVI}, 'the NAVI group holds more than the navmesh info map override'
            drop.append((start, end, entries, label))
    if not drop:
        print(f'{path.name}: no test hall, nothing to do')
        return
    data = p.d
    hedr_header = data[:p.inicio_datos]
    body = bytearray()
    cursor = p.inicio_datos
    for start, end, _, _ in sorted(drop):
        body += data[cursor:start]
        cursor = end
    body += data[cursor:]
    subs = []
    for k, v in Plugin.subrecords(p.datos(0)):
        if k == 'HEDR':
            old = struct.unpack_from('<I', v, 4)[0]
            count = old - sum(entries for _, _, entries, _ in drop)
            v = v[:4] + struct.pack('<I', count) + v[8:]
        subs.append(struct.pack('<4sH', k.encode(), len(v)) + v)
    sub_bytes = b''.join(subs)
    header = hedr_header[:4] + struct.pack('<I', len(sub_bytes)) + hedr_header[8:24] + sub_bytes
    new = header + bytes(body)
    check = path.with_suffix('.probe')
    check.write_bytes(new)
    q = Plugin(str(check))                                   # the walk must tile the new file exactly
    recount = sum(1 for t, o, s, d in q.recorrer() if t != 'TES4')
    check.unlink()
    assert recount == count, (recount, count)
    path.write_bytes(new)
    print(f'{path.name}: removed {[l.decode() for *_, l in drop]}, HEDR records+groups {old} -> {count}, '
          f'{len(data)} -> {len(new)} bytes')


if __name__ == '__main__':
    main(sys.argv[1])
