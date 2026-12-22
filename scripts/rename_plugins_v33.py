"""v33: rename the shipped plugins to the Dragonsreach Ballistae names (scripts/plugin_names_v33.py). Idempotent.

1. git mv every shipped plugin and SEQ file;
2. rewrite the MAST entries inside the dependent plugins (only the master names change, nothing else);
3. replace the plugin names in the runtime sources that look plugins up BY NAME: the DLL, the Papyrus scripts and the
   OAR conditions. Afterwards the DLL must be rebuilt and the changed scripts recompiled.
"""
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts' / 'vendor')]
from parser_esm import Plugin  # noqa: E402
import plugin_names_v33 as N  # noqa: E402

OLD_PATHS = {'mod/AstraAsedio.esp': N.MAIN, 'addons/Atalaya/AstraAsedio_Atalaya.esp': N.WATCHTOWER,
             'addons/WhiterunTorres/AstraAsedio_WhiterunTorres.esp': N.TOWERS,
             'addons/GuardAnim/AstraAsedio_GuardAnim.esp': N.GUARD_ANIMS,
             'addons/Puestos/AstraAsedio_Puestos.esp': N.OUTPOSTS, **N.SEQ}
RUNTIME_SOURCES = ['native/src/GuardRuntime.cpp', 'native/src/Plugin.cpp', 'native/include/Astra/GuardPolicy.h',
                   'mod/scripts/source/AstraAsedioGuard.psc', 'mod/scripts/source/AstraAsedioPlayerAlias.psc']
OAR = ROOT / 'addons/GuardAnim/meshes/actors/character/animations/OpenAnimationReplacer/AstraAsedioGuard'


def move():
    for old, new in OLD_PATHS.items():
        if (ROOT / old).exists():
            tracked = subprocess.run(['git', 'ls-files', '--error-unmatch', old], cwd=ROOT, capture_output=True).returncode == 0
            if tracked:
                subprocess.run(['git', 'mv', old, new], cwd=ROOT, check=True)
            else:                                              # new in v33, not committed yet
                (ROOT / old).rename(ROOT / new)
            print('moved', old, '->', new)


def rename_masters(path):
    data = path.read_bytes()
    size, = struct.unpack_from('<I', data, 4)
    subs, changed = [], []
    for k, v in Plugin.subrecords(data[24:24 + size]):
        if k == 'MAST':
            name = v.rstrip(b'\0').decode('cp1252')
            if name in N.RENAMED:
                v = N.RENAMED[name].encode('cp1252') + b'\0'
                changed.append(name)
        subs.append(struct.pack('<4sH', k.encode(), len(v)) + v)
    if changed:
        body = b''.join(subs)
        path.write_bytes(data[:4] + struct.pack('<I', len(body)) + data[8:24] + body + data[24 + size:])
        print('masters renamed in', path.name, changed)


def replace_names(path):
    text = path.read_bytes()
    new = text
    for old, name in N.RENAMED.items():
        new = new.replace(('"' + old + '"').encode(), ('"' + name + '"').encode())
    if new != text:
        path.write_bytes(new)
        print('names replaced in', path.relative_to(ROOT))


def main():
    move()
    for rel in N.SHIPPED:
        rename_masters(ROOT / rel)
    for rel in RUNTIME_SOURCES:
        replace_names(ROOT / rel)
    for config in sorted(OAR.glob('*/config.json')):
        replace_names(config)


if __name__ == '__main__':
    main()
