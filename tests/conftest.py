"""Las pruebas de la v33 leen los plugins y mallas publicados, que no estan en el repo (mod/ y addons/ son la v21).
Aca se omiten; corren en el arbol que arma scripts/stage_v33.py."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
collect_ignore = [] if (ROOT / 'mod/DragonsreachBallistae.esp').exists() else [
    'test_guard_aim_contracts.py', 'test_v29_guard_simple.py', 'test_v30_integration.py', 'test_v31_operador_malla.py',
    'test_v31_voladizos.py', 'test_v33_esl.py', 'test_v33_puestos.py']
