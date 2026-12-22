"""1.0.0: in-game text in English. Papyrus string literals (notifications and refusal reasons) and FULL names of every
shipped plugin. Idempotent: a string already in English is left alone. Only FULL changes in the plugins.

python scripts/translate_ingame_en_v33.py
"""
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts' / 'vendor')]
from parser_esm import Plugin  # noqa: E402
import plugin_names_v33 as N  # noqa: E402

PAPYRUS = {
    'AstraAsedio demo del guardia (GuardiaCiclo)': 'AstraAsedio guard demo (GuardiaCiclo)',
    'AstraAsedio GUARDIA_CICLO_MISSING: la secuencia no está en el NIF (corré build_guardia.py)':
        'AstraAsedio GUARDIA_CICLO_MISSING: the sequence is not in the NIF (run build_guardia.py)',
    'ACTOR_NOT_PLAYER: solo el jugador puede manejarla.': 'ACTOR_NOT_PLAYER: only the player can operate it.',
    'SKSE_MISSING: inicia Skyrim con SKSE64.': 'SKSE_MISSING: launch Skyrim through SKSE64.',
    'NATIVE_SIGHT_MISSING: instala AstraSight.dll 3.5.0 de esta versión.':
        'NATIVE_SIGHT_MISSING: install the AstraSight.dll of this release.',
    'NATIVE_SIGHT_MISSING: instala AstraSight.dll 3.5.4 de esta versión.':
        'NATIVE_SIGHT_MISSING: install the AstraSight.dll of this release.',
    'NATIVE_API_MISMATCH: reinstala los archivos completos de esta versión.':
        'NATIVE_API_MISMATCH: reinstall all files of this release.',
    'NATIVE_SIGHT_UNAVAILABLE: la mira nativa no está disponible.': 'NATIVE_SIGHT_UNAVAILABLE: the native sight is not available.',
    'PROPERTY_SESSION_NONE: falta AstraAsedioSessionQuest.': 'PROPERTY_SESSION_NONE: AstraAsedioSessionQuest is missing.',
    'PROPERTY_LAUNCHER_NONE: falta el arma de disparo.': 'PROPERTY_LAUNCHER_NONE: the launcher weapon is missing.',
    'PROPERTY_SHOTAMMO_NONE: falta el virote nativo.': 'PROPERTY_SHOTAMMO_NONE: the native bolt is missing.',
    'PROPERTY_STEELBOLT_NONE: falta el virote de acero.': 'PROPERTY_STEELBOLT_NONE: the steel bolt is missing.',
    'PROPERTY_GUARD_NONE: falta el coordinador de la estación.': 'PROPERTY_GUARD_NONE: the station coordinator is missing.',
    'SESSION_NOT_RUNNING: la quest de control no ha iniciado.': 'SESSION_NOT_RUNNING: the control quest has not started.',
    'PLAYER_DEAD: no se puede operar durante la muerte.': 'PLAYER_DEAD: cannot operate while dead.',
    'LOOKING_CONTROLS_DISABLED: otro control ha bloqueado la mirada.': 'LOOKING_CONTROLS_DISABLED: another control has locked the view.',
    'CAMERA_STATE_UNSUPPORTED: sal de la cámara especial para operar.': 'CAMERA_STATE_UNSUPPORTED: leave the special camera to operate.',
    'SESSION_ENTRY_CANCELLED: entrada cancelada o sesión de control ocupada.':
        'SESSION_ENTRY_CANCELLED: entry cancelled or control session busy.',
    'CAMERA_ENTRY_FAILED: no se pudo alinear la mirada.': 'CAMERA_ENTRY_FAILED: could not align the view.',
    'CAMERA_ENTRY_FAILED: primera persona no disponible.': 'CAMERA_ENTRY_FAILED: first person not available.',
    'RESET_ANIMATION_FAILED: no se pudo iniciar la recarga.': 'RESET_ANIMATION_FAILED: could not start reloading.',
    'RESET_ANIMATION_FAILED: cancelación del disparo.': 'RESET_ANIMATION_FAILED: shot cancelled.',
    'RESET_ANIMATION_FAILED: fin del disparo.': 'RESET_ANIMATION_FAILED: end of shot.',
    'Balista: ratón apunta, ataque dispara, activar sale. Necesita virotes de acero.':
        'Ballista: mouse aims, Attack fires, Activate leaves. Needs steel bolts.',
    'Balista: ': 'Ballista: ',
    'Balista: tiro continuo. Mantén Ataque; Sprint cambia el modo.': 'Ballista: repeat fire. Hold Attack; Sprint switches mode.',
    'Balista: tiro individual. Sprint cambia el modo.': 'Ballista: single shot. Sprint switches mode.',
    'Balista: falta la quest de limpieza del jugador.': 'Ballista: the player cleanup quest is missing.',
    'OPERATOR_NODE_UNAVAILABLE: la manivela aún no está cargada.': 'OPERATOR_NODE_UNAVAILABLE: the crank is not loaded yet.',
    'OPERATOR_ROOT_MATRIX_FAILED: no se pudo leer la raíz de la ballesta.':
        'OPERATOR_ROOT_MATRIX_FAILED: could not read the ballista root.',
    'OPERATOR_ROOT_MATRIX_INVALID: transformación no finita.': 'OPERATOR_ROOT_MATRIX_INVALID: non-finite transform.',
    'OPERATOR_ROOT_SCALE_INVALID: escala no válida.': 'OPERATOR_ROOT_SCALE_INVALID: invalid scale.',
    'OPERATOR_POSITION_INVALID: posición no finita.': 'OPERATOR_POSITION_INVALID: non-finite position.',
    'OPERATOR_OUT_OF_RANGE: Acércate a la manivela. dx=': 'OPERATOR_OUT_OF_RANGE: move closer to the crank. dx=',
    'NATIVE_SIGHT_NOT_READY: la mira nativa no está activa (cambió la cámara o el contexto).':
        'NATIVE_SIGHT_NOT_READY: the native sight is not active (camera or context changed).',
    'NATIVE_SIGHT_NOT_READY: se perdió la mira nativa.': 'NATIVE_SIGHT_NOT_READY: the native sight was lost.',
    'SESSION_CONTEXT_LOST: la sesión de control ya no es válida.': 'SESSION_CONTEXT_LOST: the control session is no longer valid.',
    'NATIVE_SIGHT_BEGIN_FAILED: la mira rechazó la entrada.': 'NATIVE_SIGHT_BEGIN_FAILED: the sight refused the entry.',
    'NATIVE_SIGHT_ENTRY_TIMEOUT: la mira no estuvo lista a tiempo.': 'NATIVE_SIGHT_ENTRY_TIMEOUT: the sight was not ready in time.',
    'NATIVE_SIGHT_THAW_FAILED: se perdió la mira nativa.': 'NATIVE_SIGHT_THAW_FAILED: the native sight was lost.',
    'NATIVE_SIGHT_SAMPLE_FAILED: se perdió la mira nativa.': 'NATIVE_SIGHT_SAMPLE_FAILED: the native sight was lost.',
    'NATIVE_SIGHT_OPERATION_INVALID: se perdió la mira o su contexto.': 'NATIVE_SIGHT_OPERATION_INVALID: the sight or its context was lost.',
    'NATIVE_SIGHT_FREEZE_FAILED: no se pudo fijar el disparo.': 'NATIVE_SIGHT_FREEZE_FAILED: could not lock the shot.',
    'MODEL_NOT_LOADED: la malla aún no está cargada.': 'MODEL_NOT_LOADED: the mesh is not loaded yet.',
    'MATRIX_READ_FAILED: no se pudieron capturar los controles de giro.': 'MATRIX_READ_FAILED: could not capture the turning controls.',
    'SHOT_AIM_SAMPLE_FAILED: mirada no disponible o sesión cancelada.': 'SHOT_AIM_SAMPLE_FAILED: view unavailable or session cancelled.',
    'SHOT_NO_STEEL_BOLT: necesita un virote de acero.': 'SHOT_NO_STEEL_BOLT: needs a steel bolt.',
    'SHOT_NO_STEEL_BOLT: antes del lanzamiento.': 'SHOT_NO_STEEL_BOLT: before launch.',
    'SHOT_STALE_BEFORE_FREEZE: sesión cancelada durante el apuntado.': 'SHOT_STALE_BEFORE_FREEZE: session cancelled while aiming.',
    'SHOT_STALE_AFTER_PREFLIGHT: el disparo se canceló durante la comprobación.':
        'SHOT_STALE_AFTER_PREFLIGHT: the shot was cancelled during the check.',
    'FIRE_ANIMATION_FAILED: PlayGamebryoAnimation devolvió false.': 'FIRE_ANIMATION_FAILED: PlayGamebryoAnimation returned false.',
    'SHOT_NATIVE_PREFLIGHT_FAILED: pose congelada o boca no válida.': 'SHOT_NATIVE_PREFLIGHT_FAILED: frozen pose or muzzle invalid.',
    'SHOT_MATRIX_READ_FAILED: raíz o ProjectileNode.': 'SHOT_MATRIX_READ_FAILED: root or ProjectileNode.',
    'SHOT_POSITION_READ_FAILED: raíz o ProjectileNode.': 'SHOT_POSITION_READ_FAILED: root or ProjectileNode.',
    'SHOT_MATRIX_INVALID: índice=': 'SHOT_MATRIX_INVALID: index=',
    'SHOT_POSITION_INVALID: índice=': 'SHOT_POSITION_INVALID: index=',
}

FULL = {
    'Balista de asedio': 'Siege Ballista',
    'Balista del artillero': "Gunner's Ballista",
    'Balista baja del artillero': "Gunner's Low Ballista",
    'Virote de balista': 'Ballista Bolt',
    'Suministro de virotes de acero': 'Steel Bolt Supply',
    'Artillero de Carrera Blanca': 'Whiterun Gunner',
    'Balista de la guardia': 'Guard Ballista',
    'Balista de los bandidos': 'Bandit Ballista',
}


def papyrus():
    changed = []
    for psc in sorted((ROOT / 'mod/scripts/source').glob('*.psc')):
        raw = psc.read_bytes()
        text = raw.decode('utf-8-sig')
        new = text
        for es, en in sorted(PAPYRUS.items(), key=lambda kv: -len(kv[0])):
            new = new.replace('"' + es + '"', '"' + en + '"')
        if new != text:
            psc.write_bytes((b'\xef\xbb\xbf' if raw.startswith(b'\xef\xbb\xbf') else b'') + new.encode('utf-8'))
            changed.append(psc.stem)
    return changed


def plugin(path):
    data = bytes(Path(path).read_bytes())
    p = Plugin(str(path))
    changed = []

    def rebuild(start, end):
        chunk = bytearray()
        pos = start
        while pos < end:
            kind = data[pos:pos + 4]
            size, = struct.unpack_from('<I', data, pos + 4)
            if kind == b'GRUP':
                inner = rebuild(pos + 24, pos + size)
                chunk += kind + struct.pack('<I', 24 + len(inner)) + data[pos + 8:pos + 24] + inner
                pos += size
                continue
            raw = data[pos:pos + 24 + size]
            flags, = struct.unpack_from('<I', raw, 8)
            if not flags & 0x40000:
                subs = Plugin.subrecords(raw[24:])
                full = dict(subs).get('FULL')
                name = full.rstrip(b'\0').decode('cp1252') if full else None
                if name in FULL:
                    new = FULL[name].encode('cp1252') + b'\0'
                    changed.append(name)
                    body = b''.join(struct.pack('<4sH', k.encode(), len(new if k == 'FULL' else v)) + (new if k == 'FULL' else v)
                                    for k, v in subs)
                    raw = raw[:4] + struct.pack('<I', len(body)) + raw[8:24] + body
            chunk += raw
            pos += 24 + size
        return chunk

    out = data[:p.inicio_datos] + bytes(rebuild(p.inicio_datos, len(data)))
    Path(path).write_bytes(out)
    return changed


if __name__ == '__main__':
    print('papyrus', papyrus())
    for rel in N.SHIPPED:
        print(rel, plugin(ROOT / rel))

HEADER = {   # TES4 SNAM (description shown by mod managers); author CNAM for all
    'DragonsreachBallistae.esp': 'Dragonsreach Ballistae: siege ballista at the Western Watchtower and Whiterun gunners',
    'DragonsreachBallistae_Watchtower.esp': 'Dragonsreach Ballistae: Western Watchtower ballista placement',
    'DragonsreachBallistae_WhiterunTowers.esp': 'Dragonsreach Ballistae: Whiterun wall tower ballistae',
    'DragonsreachBallistae_GuardAnims.esp': 'Dragonsreach Ballistae: guard animation gates and operator sensors',
    'DragonsreachBallistae_Outposts.esp': 'Dragonsreach Ballistae: Whiterun gate post and three bandit camps',
}
AUTHOR = 'FacundoSu1986'


def header(path):
    data = Path(path).read_bytes()
    size, = struct.unpack_from('<I', data, 4)
    subs = Plugin.subrecords(data[24:24 + size])
    vals = {'CNAM': AUTHOR.encode('cp1252') + b'\0', 'SNAM': HEADER[Path(path).name].encode('cp1252') + b'\0'}
    body = b''.join(struct.pack('<4sH', k.encode(), len(vals.get(k, v))) + vals.get(k, v) for k, v in subs)
    Path(path).write_bytes(data[:4] + struct.pack('<I', len(body)) + data[8:24] + body + data[24 + size:])


if __name__ == '__main__':
    for rel in N.SHIPPED:
        header(ROOT / rel)
    print('headers ok')
