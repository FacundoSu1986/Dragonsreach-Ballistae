"""Arma un arbol v33 completo fuera del repo para correr sus pruebas y sus scripts.

mod/ y addons/ del repo son el paquete v21; los plugins, mallas y .pex de la v33 estan solo en el ZIP publicado. Este
script junta los scripts, pruebas y fuente nativa del repo con ese ZIP y con la carpeta de la v30 (de ella salen el
paquete v27 de referencia y las colisiones de apoyo de los voladizos). No escribe en el repo ni en la v30.

    python scripts/stage_v33.py --zip DragonsreachBallistae-1.0.1-SE1.6.1170.zip --v30 Ballesta_Astra_v30 --out ARBOL

Despues, dentro de ARBOL, correr con pytest las pruebas que lista tests/conftest.py.
"""
import argparse
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

import plugin_names_v33 as N

ROOT = Path(__file__).resolve().parents[1]
MESHES = {'addons/Atalaya': ('torre_atalaya_v20.nif',),
          'addons/WhiterunTorres': ('voladizo_este.nif', 'voladizo_oeste.nif'),
          'addons/Puestos': ('ballesta_bandido.nif', 'puesto_campo.nif', 'puesto_puerta.nif')}   # el resto: mod/
FROM_V30 = ('dist/AstraAsedio_QA_v27_Unificado_MO2.zip', 'dist/MANIFEST_v27.json', 'reports/v15_platform_support_refs.json')


def destination(name):
    """Ruta en el arbol de un archivo del ZIP publicado; None si las pruebas no lo usan."""
    base = name.rsplit('/', 1)[-1]
    for rel in N.SHIPPED + tuple(N.SEQ.values()):
        if base == Path(rel).name:
            return rel
    if name.startswith('meshes/AstraAsedio/'):
        return next((d for d, files in MESHES.items() if base in files), 'mod') + '/' + name
    if name.startswith('meshes/actors/'):
        return 'addons/GuardAnim/' + name
    if name.startswith(('scripts/', 'SKSE/')):
        return 'mod/' + name
    if name.startswith('Source/Scripts/'):
        return 'mod/scripts/source/' + base
    return None


def disassemble(out):
    """reports/papyrus_bytecode a partir de los .pex del ZIP, con el PapyrusAssembler de config.json."""
    exe = Path(json.loads((ROOT / 'config.json').read_text('utf-8'))['runtime']) / 'Papyrus Compiler/PapyrusAssembler.exe'
    if not exe.is_file():
        print('sin PapyrusAssembler: fallaran las pruebas que leen reports/papyrus_bytecode')
        return
    folder = out / 'reports/papyrus_bytecode'
    folder.mkdir(parents=True, exist_ok=True)
    for pex in sorted((out / 'mod/scripts').glob('*.pex')):
        copy = Path(shutil.copy2(pex, folder))
        subprocess.run([str(exe), pex.stem, '-D'], cwd=folder, check=True, capture_output=True)
        copy.unlink()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--zip', type=Path, required=True)
    ap.add_argument('--v30', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True, help='carpeta nueva')
    a = ap.parse_args()
    a.out.mkdir(parents=True)          # falla si ya existe: nunca pisa nada
    for folder in ('scripts', 'tests', 'native', 'docs/release'):
        shutil.copytree(ROOT / folder, a.out / folder, ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copy2(ROOT / 'config.json', a.out)
    old = 'addons/Atalaya/meshes/AstraAsedio/torre_atalaya_v21.nif'
    files = {old: (ROOT / old).read_bytes(), **{rel: (a.v30 / rel).read_bytes() for rel in FROM_V30}}
    with zipfile.ZipFile(a.zip) as z:
        for name in z.namelist():
            rel = destination(name)
            if rel:
                files[rel] = z.read(name)
    for rel, data in files.items():
        path = a.out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    disassemble(a.out)
    print('STAGE_V33_OK', a.out, len(files), 'archivos del ZIP y de la v30')


if __name__ == '__main__':
    main()
