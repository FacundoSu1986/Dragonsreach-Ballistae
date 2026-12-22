"""Package Dragonsreach Ballistae for Nexus: the Data-root main file for runtime 1.6.1170 and the source archive.
Both ZIPs are reproducible.

Preflight (the archive is not written if any fails): every shipped plugin is ESL-flagged and obeys the light rules;
the scene still equals the delivered v27 one plus the declared deltas; the DLL is the verified SKSE plugin; every .pex
is the one recorded in reports/plugin_compile.json; every mesh a plugin points at is shipped and only those are.

python scripts/package_v33.py
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts' / 'vendor')]
from package_v19 import archive  # noqa: E402
from parser_esm import Plugin  # noqa: E402
import plugin_names_v33 as N  # noqa: E402

VERSION = '1.0.1'
NAME = 'DragonsreachBallistae'
DOCS = 'Docs/' + NAME
STAMP = (2026, 10, 17, 0, 0, 0)
RUNTIME, SKSE = '1.6.1170', '2.2.6'
DLL = ROOT / 'mod/SKSE/Plugins/AstraSight.dll'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(*args):
    r = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f'preflight failed: {" ".join(args)}\n{r.stdout[-2000:]}{r.stderr[-2000:]}')
    return r.stdout.strip().splitlines()[-1] if r.stdout.strip() else ''


def referenced_meshes():
    sep = chr(92)
    out = set()
    for rel in N.SHIPPED:
        p = Plugin(str(ROOT / rel))
        for t, o, n, d in p.recorrer():
            if t in ('GRUP', 'TES4'):
                continue
            model = dict(Plugin.subrecords(p.datos(o))).get('MODL')
            if model:
                out.add(model.rstrip(b'\0').decode('cp1252').replace(sep, '/').lower())
    return out


def main():
    print(run('scripts/esl_flag_v33.py', '--check'))
    print(run('scripts/verify_resources_v30.py'))
    compiled = {Path(e['pex'].replace(chr(92), '/')).name: e['sha256']
                for e in json.loads((ROOT / 'reports/plugin_compile.json').read_text())['scripts']}

    entries = {}
    for rel in N.SHIPPED:
        entries[Path(rel).name] = ROOT / rel
    for pex in sorted((ROOT / 'mod/scripts').glob('*.pex')):
        assert compiled.get(pex.name) == sha(pex), f'{pex.name} is not the recorded compile'
        entries['scripts/' + pex.name] = pex
    for psc in sorted((ROOT / 'mod/scripts/source').glob('*.psc')):
        entries['Source/Scripts/' + psc.name] = psc
    for new in N.SEQ.values():
        entries['seq/' + Path(new).name] = ROOT / new

    wanted = referenced_meshes()
    found = set()
    for folder in ('mod', 'addons/Atalaya', 'addons/WhiterunTorres', 'addons/Puestos'):
        for nif in sorted((ROOT / folder / 'meshes').rglob('*.nif')):
            rel = nif.relative_to(ROOT / folder / 'meshes').as_posix()
            if rel.lower() in wanted:
                entries['meshes/' + rel] = nif
                found.add(rel.lower())
    ours = {m for m in wanted if m.startswith('astraasedio/')}
    assert ours <= found, f'referenced meshes missing: {sorted(ours - found)}'
    anim = ROOT / 'addons/GuardAnim/meshes'
    for f in sorted(anim.rglob('*')):
        if f.is_file() and f.suffix.lower() in ('.hkx', '.json'):
            entries['meshes/' + f.relative_to(anim).as_posix()] = f

    entries[DOCS + '/README.md'] = ROOT / 'docs/release/README.md'
    entries[DOCS + '/CHANGELOG.md'] = ROOT / 'docs/release/CHANGELOG.md'
    for lic in sorted((ROOT / 'native/licenses').iterdir()):
        if lic.is_file():
            entries[DOCS + '/Licenses/' + lic.name] = lic

    plugins = [n for n in entries if n.endswith('.esp')]
    assert sorted(plugins) == sorted(Path(r).name for r in N.SHIPPED)
    assert not [n for n in entries if re.search(r'AstraAsedio[A-Za-z_]*\.(esp|seq)$', n)], 'old plugin name in the archive'

    run('native/verify_binary.py')
    entries['SKSE/Plugins/AstraSight.dll'] = DLL
    tag = 'SE' + RUNTIME
    filename = f'{NAME}-{VERSION}-{tag}.zip'
    report = archive(filename, entries, public=True, stamp=STAMP)
    again = archive(filename, entries, public=True, stamp=STAMP)
    assert report['sha256'] == again['sha256'], 'archive is not reproducible'

    source = {}
    for folder in ('native/src', 'native/include', 'native/tests'):
        for f in sorted((ROOT / folder).rglob('*')):
            if f.is_file() and f.suffix.lower() in ('.cpp', '.h', '.py'):
                source[f.relative_to(ROOT).as_posix()] = f
    source['native/CMakeLists.txt'] = ROOT / 'native/CMakeLists.txt'
    for psc in sorted((ROOT / 'mod/scripts/source').glob('*.psc')):
        source['papyrus/' + psc.name] = psc
    source['README.md'] = ROOT / 'docs/release/README.md'
    for lic in sorted((ROOT / 'native/licenses').iterdir()):
        if lic.is_file():
            source['Licenses/' + lic.name] = lic
    source_report = archive(f'{NAME}-{VERSION}-source.zip', source, public=True, stamp=STAMP)

    manifest = {'mod': 'Dragonsreach Ballistae', 'version': VERSION, 'variant': tag, 'runtime': RUNTIME,
                'skse_minimum': SKSE, 'skse_plugin': 'AstraSight 3.6.3', 'esl_plugins': plugins,
                'archive': {'file': filename, 'sha256': report['sha256'], 'bytes': report['bytes'], 'files': len(entries)},
                'source_archive': {'file': Path(source_report['path']).name, 'sha256': source_report['sha256']},
                'files_sha256': {n: sha(p) for n, p in sorted(entries.items())}}
    (ROOT / 'dist' / f'MANIFEST_{NAME}-{VERSION}-{tag}.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (ROOT / 'dist' / f'SHA256_{NAME}-{VERSION}.txt').write_text(
        f"{report['sha256']}  {filename}\n{source_report['sha256']}  {Path(source_report['path']).name}\n")
    print('PACKAGE_V33_OK', filename, report['bytes'], report['sha256'], len(entries), 'files')


if __name__ == '__main__':
    main()
