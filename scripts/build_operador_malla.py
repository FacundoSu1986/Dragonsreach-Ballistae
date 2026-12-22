# -*- coding: utf-8 -*-
"""v31/v32: el operador pasa a ser parte del modelo de la ballesta (sin NPC), en una canasta colgante.

Por que: v29/v30 mantenian un NPC vivo sobre la orbita del puesto escribiendole la posicion en
cada cuadro. El log del 2026-10-12 15:40 mostro lo que eso tiene de fragil: los dos guardias se
fueron caminando ~300-400 u en 4 s, el limite de 5 u por cuadro impidio traerlos de vuelta y el
puesto quedo muerto (240 rechazos "actor outside radius151"). Aqui el guardia es geometria del
propio NIF, colgada de `CTRL_GIRO_360`: gira con la ballesta por construccion y no tiene IA que
pueda abandonarlo.

Que agrega al NIF (v32, la canasta colgante; ver el bloque de constantes):
  - nodo `OPERADOR_SOPORTE` (hijo de `CTRL_GIRO_360`, identidad en reposo): la canasta. El guardia de
    Carrera Blanca (cuera Stormcloak con textura Whiterun, botas, yelmo, manos y cabeza vanilla) de pie
    en una tina de madera con aros de hierro, con las munecas en las asas; el bastidor (largueros +
    yugo) y los herrajes (aros, collares de las guias, ojos de las cadenas). La DLL solo le cambia la z
    de la traslacion (`GuardRuntime.cpp` hangBasket == `colgado()` de aca).
  - nodos `CADENA_I` / `CADENA_D` (hijos de la canasta): cadenas tensas del ojo del bastidor al ojo del
    colgadero; la DLL las reorienta cada cuadro.
  - `Colgadero_herraje` bajo `CTRL_ELEVACION`: travesaño pasante en el culatin, pletinas y ojos.
  - `Guia_postes` / `Guia_zunchos` bajo `CTRL_GIRO_360`: las dos guias verticales, su base y el brazo
    hasta el pedestal.

La ballesta se mueve sola (yaw/pitch los escribe la DLL en los nodos del NIF). Edita el NIF con la biblioteca nifly (PyNifly) EN SITIO: no hay round-trip
por Blender, asi que `ProjectileNode`, `AstraSightCameraNode`, `OperatorNode`, las secuencias
Fire/Reset y la colision quedan intactos (ver `verificar()`).

Uso:  python scripts/build_operador_malla.py <entrada.nif> <salida.nif> [--extraido DIR] [--addon DIR]
"""
import argparse, json, math, os, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ADDON = Path(os.environ.get('PYNIFLY_ADDON') or Path(os.environ.get('APPDATA', '')) /
             'Blender Foundation/Blender/4.4/scripts/addons/io_scene_nifly')
EXTRAIDO = Path(json.loads((ROOT / 'config.json').read_text('utf-8'))['extracted'])

YAW_Z = 99.5            # CTRL_GIRO_360 en coordenadas de la raiz (los hijos se expresan restando esto)
ESCALA = 1.03           # naturalHeight del NPC que reemplaza
PITCH_PIVOT_Z = 117.0   # CTRL_ELEVACION en coordenadas de la raiz

# ---- v32: la canasta colgante (pedido del usuario, 2026-10-14: "deberia estar como en una canasta que se mueva
# solidaria a la ballesta tipo sidecar pero que lo mantenga vertical al guardia ... mas coherente con fisicas de
# la realidad").
#
# Mecanismo: la canasta CUELGA de dos cadenas cuyo ojo superior esta en un colgadero de hierro abulonado al culatin
# (se mueve con el cabeceo) y CORRE por dos guias verticales fijas al giro (detras del guardia, atraviesan el piso y
# el aro superior de la canasta). Cuando el cañon baja, el culatin sube y las cadenas levantan la canasta; cuando el
# cañon sube, la canasta baja por su peso. Las guias impiden que pendule: la canasta solo se traslada en vertical,
# asi que el guardia queda siempre vertical y todo lo que esta en la canasta queda detras de y = 150,5, el punto mas
# atrasado que alcanza el culatin con cualquier cabeceo (el radio maximo de la parte trasera alrededor del pivote).
# Un pendulo libre colgado del culatin (la idea anterior) se hamacaba 42 grados contra la parte baja del culatin.
#
# Todo en coordenadas de la raiz de la ballesta en reposo (yaw 0, pitch 0); la cubierta esta en z = 0.
GUARDIA_Y = 178.3       # eje del guardia (raiz del esqueleto); sus dedos llegan a y = GUARDIA_Y - 22,5 = 155,8
PISO_Z = 48.6           # cara superior del piso = suela de las botas (que se hunden 0,5)
MANOS = (26.0, GUARDIA_Y - 6.0, PISO_Z + 80.0)    # munecas sobre las asas, 22 u mas abajo que en v32 (v32.1, pedido del usuario: "bajar las manos"; mas abajo no llegan los brazos)
CANASTA_Y = GUARDIA_Y + 3.0                       # centro de la tina: 3 u detras del guardia, para que las guias quepan
CANASTA_RO, CANASTA_RI = 28.0, 26.0               # radio exterior / interior: frente exterior en y = 153,3
CANASTA_ALTO = 52.0                               # del piso al borde (medio muslo)
PISO_GROSOR = 5.0
# Bastidor: dos largueros a los costados de la tina y un yugo delante; las cadenas se enganchan en la punta delantera.
LARGUERO_X = 42.0
LARGUERO_Y = (139.0, 184.0)
LARGUERO_ALTO = 6.0                               # de PISO_Z - 6 a PISO_Z
# Cadenas: ojo superior A en el colgadero del culatin (marco CTRL_ELEVACION), ojo inferior B sobre el larguero.
# A esta 35 u por debajo del pivote: asi su avance hacia adelante es parecido en los dos extremos del cabeceo
# (-12 u a -42 grados, -14 u a +15) y la cadena nunca se inclina mas de ~27 grados.
CADENA_A = (42.0, 143.0, 82.0)
CADENA_B = (42.0, 143.0, PISO_Z + 2.0)
CADENA_L = CADENA_A[2] - CADENA_B[2]
# Guias: dos postes de madera fijos al giro (marco CTRL_GIRO_360) detras del guardia, dentro de la tina. La espalda
# del guardia llega a y = GUARDIA_Y + 16,3 entre |x| = 5 y 10 (a la altura de los codos): 1,5 u de aire delante de
# cada poste y 2,4 u hasta la pared interior de la tina.
GUIA_X, GUIA_Y, GUIA_R = 12.0, GUARDIA_Y + 20.3, 2.5
BRAZO_Y0 = 79.0                                   # el brazo que une las guias con el pedestal arranca en su borde
BASE_ALTO = 7.0                                   # base de las guias y brazo, sobre la cubierta


def _rx(deg):
    import math
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return ((1.0, 0.0, 0.0), (0.0, c, s), (0.0, -s, c))   # la DLL escribe rx(-pitch): y' = c*y + s*z ; z' = -s*y + c*z


def colgado(pitch):
    """Lo que hace la DLL (GuardRuntime.cpp hangBasket) para un cabeceo: devuelve (dz, A, B) con dz la traslacion
    vertical de OPERADOR_SOPORTE y A/B los ojos de la cadena izquierda (x > 0) en coordenadas de la raiz."""
    import math
    R = _rx(pitch)
    a = (CADENA_A[0], CADENA_A[1], CADENA_A[2] - PITCH_PIVOT_Z)
    A = tuple(sum(R[i][k] * a[k] for k in range(3)) for i in range(3))
    A = (A[0], A[1], A[2] + PITCH_PIVOT_Z)
    dy = A[1] - CADENA_B[1]
    bz = A[2] - math.sqrt(CADENA_L * CADENA_L - dy * dy)
    return bz - CADENA_B[2], A, (CADENA_B[0], CADENA_B[1], bz)


# ---------------------------------------------------------------- matematica
def M(tb):
    m = np.eye(4)
    m[:3, :3] = np.array([list(tb.rotation[i]) for i in range(3)], float) * float(tb.scale)
    m[:3, 3] = list(tb.translation)
    return m


def rot_between(a, b):
    a = a / np.linalg.norm(a); b = b / np.linalg.norm(b)
    v = np.cross(a, b); c = float(np.dot(a, b)); s = np.linalg.norm(v)
    if s < 1e-9:
        if c > 0:
            return np.eye(3)
        axis = np.cross(a, [1, 0, 0]);
        if np.linalg.norm(axis) < 1e-6:
            axis = np.cross(a, [0, 1, 0])
        axis /= np.linalg.norm(axis)
        return 2 * np.outer(axis, axis) - np.eye(3)
    k = v / s
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + s * K + (1 - c) * (K @ K)


def rot_from_z(d):
    """Rotation (rows, R @ v) taking +Z onto the unit vector d."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    return rot_between(np.array([0.0, 0.0, 1.0]), d)


def about(R, pivot):
    X = np.eye(4); X[:3, :3] = R; X[:3, 3] = pivot - R @ pivot
    return X


# ---------------------------------------------------------------- esqueleto
class Esqueleto:
    def __init__(self, nif):
        self.nodes = nif.nodes
        self.hijos = {n: [] for n in self.nodes}
        self.world = {}
        for name, node in self.nodes.items():
            p = node.parent
            if p is not None and p.name in self.nodes:
                self.hijos[p.name].append(name)
        for name in self.nodes:
            self._w(name)

    def _w(self, name):
        if name in self.world:
            return self.world[name]
        node = self.nodes[name]
        loc = M(node.transform)
        p = node.parent
        w = (self._w(p.name) @ loc) if (p is not None and p.name in self.nodes) else loc
        self.world[name] = w
        return w

    def subarbol(self, name):
        out, pila = [], [name]
        while pila:
            n = pila.pop(); out.append(n); pila.extend(self.hijos[n])
        return out

    def pos(self, name):
        return self.world[name][:3, 3].copy()

    def rotar(self, name, R, pivot):
        X = about(R, pivot)
        for n in self.subarbol(name):
            self.world[n] = X @ self.world[n]

    def brazo(self, lado, objetivo, polo):
        """IK analitico de dos huesos: la muneca (hueso Hand) llega a `objetivo`."""
        up, fo, ha = (f'NPC {lado} UpperArm [{lado}Uar]', f'NPC {lado} Forearm [{lado}Lar]', f'NPC {lado} Hand [{lado}Hnd]')
        S, E0, H0 = self.pos(up), self.pos(fo), self.pos(ha)
        l1, l2 = np.linalg.norm(E0 - S), np.linalg.norm(H0 - E0)
        d = np.linalg.norm(objetivo - S)
        lim = l1 + l2 - 0.05
        if d > lim:
            raise ValueError(f'{lado}: objetivo fuera de alcance d={d:.1f} > {lim:.1f}')
        u = (objetivo - S) / d
        a = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
        h = math.sqrt(max(l1 * l1 - a * a, 0))
        pp = polo - np.dot(polo, u) * u; pp /= np.linalg.norm(pp)
        E = S + a * u + h * pp
        self.rotar(up, rot_between(E0 - S, E - S), S)
        F = self.pos(ha) - self.pos(fo)
        self.rotar(fo, rot_between(F, objetivo - self.pos(fo)), self.pos(fo))
        return float(np.linalg.norm(self.pos(ha) - objetivo))


# ---------------------------------------------------------------- piel
def piel(shape, esq, G):
    """Skinning lineal con el esqueleto posado. Devuelve verts/normales en el marco de salida."""
    v = np.array(shape.verts, float)
    n = np.array(shape.normals, float) if shape.normals is not None and len(shape.normals) == len(v) else None
    acc = np.zeros_like(v); nacc = np.zeros_like(v); wsum = np.zeros(len(v))
    for bn in shape.bone_names:
        if bn not in esq.world:
            continue
        T = esq.world[bn] @ M(shape.get_shape_skin_to_bone(bn))
        for vi, w in shape.bone_weights.get(bn, []):
            acc[vi] += w * (T[:3, :3] @ v[vi] + T[:3, 3]); wsum[vi] += w
            if n is not None:
                nacc[vi] += w * (T[:3, :3] @ n[vi])
    vacio = wsum <= 0
    if vacio.any():                       # sin peso: queda donde esta, con la transformacion del shape
        SX = M(shape.transform)
        acc[vacio] = (SX[:3, :3] @ v[vacio].T).T + SX[:3, 3]; wsum[vacio] = 1
        if n is not None:
            nacc[vacio] = (SX[:3, :3] @ n[vacio].T).T
    p = acc / wsum[:, None]
    p = (G[:3, :3] @ p.T).T + G[:3, 3]
    if n is not None:
        q = (G[:3, :3] @ (nacc / wsum[:, None]).T).T
        q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)
    else:
        q = None
    return p, q


# ---------------------------------------------------------------- primitivas
def caja(c, d):
    hx, hy, hz = d[0] / 2, d[1] / 2, d[2] / 2
    P = []; T = []; U = []; N = []
    caras = [((0, 0, 1), [(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]),
             ((0, 0, -1), [(-1, 1, -1), (1, 1, -1), (1, -1, -1), (-1, -1, -1)]),
             ((1, 0, 0), [(1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)]),
             ((-1, 0, 0), [(-1, 1, -1), (-1, -1, -1), (-1, -1, 1), (-1, 1, 1)]),
             ((0, 1, 0), [(1, 1, -1), (-1, 1, -1), (-1, 1, 1), (1, 1, 1)]),
             ((0, -1, 0), [(-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)])]
    for nrm, cs in caras:
        b = len(P)
        for s in cs:
            P.append((c[0] + s[0] * hx, c[1] + s[1] * hy, c[2] + s[2] * hz)); N.append(nrm)
        ejes = [i for i in range(3) if nrm[i] == 0]
        for s in cs:
            U.append(((s[ejes[0]] * .5 + .5) * d[ejes[0]] / 30.0, (s[ejes[1]] * .5 + .5) * d[ejes[1]] / 30.0))
        T += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    return P, T, U, N


def cilindro(a, b, r, lados=10, tapas=True):
    a = np.array(a, float); b = np.array(b, float); ax = b - a; L = np.linalg.norm(ax); ax /= L
    t = np.cross(ax, [0, 0, 1.0]);
    if np.linalg.norm(t) < 1e-6:
        t = np.cross(ax, [1.0, 0, 0])
    t /= np.linalg.norm(t); s = np.cross(ax, t)
    P = []; T = []; U = []; N = []
    for i in range(lados + 1):
        ang = 2 * math.pi * i / lados; nrm = math.cos(ang) * t + math.sin(ang) * s
        for pt in (a, b):
            P.append(tuple(pt + nrm * r)); N.append(tuple(nrm)); U.append((i / lados * 2 * math.pi * r / 30.0, 0 if pt is a else L / 30.0))
    for i in range(lados):
        k = 2 * i; T += [(k, k + 2, k + 3), (k, k + 3, k + 1)]
    if tapas:
        for pt, sgn in ((a, -1), (b, 1)):
            c0 = len(P); P.append(tuple(pt)); N.append(tuple(sgn * ax)); U.append((.5, .5))
            for i in range(lados + 1):
                ang = 2 * math.pi * i / lados; q = pt + r * (math.cos(ang) * t + math.sin(ang) * s)
                P.append(tuple(q)); N.append(tuple(sgn * ax)); U.append((.5 + .5 * math.cos(ang), .5 + .5 * math.sin(ang)))
            for i in range(lados):
                T.append((c0, c0 + 1 + i, c0 + 2 + i) if sgn > 0 else (c0, c0 + 2 + i, c0 + 1 + i))
    return P, T, U, N


def unir(partes):
    P = []; T = []; U = []; N = []
    for p, t, u, n in partes:
        b = len(P); P += p; U += u; N += n; T += [(x + b, y + b, z + b) for x, y, z in t]
    return P, T, U, N


# ---------------------------------------------------------------- primitivas de la canasta
def tubo(c, z0, z1, ro, ri, lados=24):
    """Cilindro hueco vertical de centro c = (x, y): paredes exterior e interior y los dos anillos."""
    cx, cy = c
    P = []; T = []; U = []; N = []
    for r, sgn in ((ro, 1), (ri, -1)):
        b = len(P)
        for i in range(lados + 1):
            ang = 2 * math.pi * i / lados
            for z in (z0, z1):
                P.append((cx + r * math.cos(ang), cy + r * math.sin(ang), z)); N.append((sgn * math.cos(ang), sgn * math.sin(ang), 0.0))
                U.append((i / lados * 2 * math.pi * r / 30.0, (z - z0) / 30.0))
        for i in range(lados):
            k = b + 2 * i
            T += [(k, k + 2, k + 3), (k, k + 3, k + 1)] if sgn > 0 else [(k, k + 3, k + 2), (k, k + 1, k + 3)]
    for z, sgn in ((z1, 1), (z0, -1)):
        b = len(P)
        for i in range(lados + 1):
            ang = 2 * math.pi * i / lados
            for r in (ri, ro):
                P.append((cx + r * math.cos(ang), cy + r * math.sin(ang), z)); N.append((0.0, 0.0, float(sgn)))
                U.append((i / lados * 2 * math.pi * ro / 30.0, (r - ri) / 30.0))
        for i in range(lados):
            k = b + 2 * i
            T += [(k, k + 1, k + 3), (k, k + 3, k + 2)] if sgn > 0 else [(k, k + 3, k + 1), (k, k + 2, k + 3)]
    return P, T, U, N


def eslabon(centro, u, w, recta, radio, alambre, n=14, m=6):
    """Eslabon (o anillo si recta = 0): toro de linea media 'estadio' en el plano (u, w), largo total
    2 * (recta + radio) a lo largo de u. `alambre` es el radio de la seccion."""
    centro = np.asarray(centro, float); u = np.asarray(u, float); w = np.asarray(w, float)
    pn = np.cross(u, w)
    linea = []                                    # (punto, tangente) en sentido antihorario visto desde pn
    for extremo, signo in ((recta, 1), (-recta, -1)):
        for k in range(n):
            a = -math.pi / 2 + math.pi * k / n
            d = signo * (math.cos(a) * u) + signo * (math.sin(a) * w)
            t = signo * (-math.sin(a) * u) + signo * (math.cos(a) * w)
            linea.append((centro + extremo * u + radio * d, t))
    P = []; T = []; U = []; N = []
    total = len(linea)
    for i, (c, t) in enumerate(linea + linea[:1]):
        t = t / np.linalg.norm(t); na = np.cross(t, pn); na /= np.linalg.norm(na)
        for j in range(m + 1):
            f = 2 * math.pi * j / m
            nrm = math.cos(f) * na + math.sin(f) * pn
            P.append(tuple(c + alambre * nrm)); N.append(tuple(nrm)); U.append((i / total, j / m))
    for i in range(total):
        for j in range(m):
            a0 = i * (m + 1) + j; a1 = (i + 1) * (m + 1) + j
            T += [(a0, a1, a1 + 1), (a0, a1 + 1, a0 + 1)]
    return P, T, U, N


def cadena(largo, eslabones=4, recta=2.5, radio=2.1, alambre=0.75):
    """Cadena tensa a lo largo de +Z, de z = 0 (ojo de abajo) a z = largo (ojo de arriba); eslabones alternados."""
    medio = recta + radio
    paso = (largo - 2 * medio) / (eslabones - 1)
    partes = []
    for k in range(eslabones):
        w = (1.0, 0.0, 0.0) if k % 2 == 0 else (0.0, 1.0, 0.0)
        partes.append(eslabon((0.0, 0.0, medio + k * paso), (0.0, 0.0, 1.0), w, recta, radio, alambre))
    return unir(partes)


def ojo(centro):
    """Ojo de hierro (anillo en el plano y-z, eje del perno a lo largo de x)."""
    return eslabon(centro, (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), 0.0, 2.2, 0.9, n=8, m=6)


# ---------------------------------------------------------------- principal
PITCH_MIN = -42.0       # GuardPitchMin (native/include/Astra/GuardPolicy.h): la canasta mas alta
ELEMENTOS_SOPORTE = {}


def guia_tope():
    """Cota de los postes guia: el aro superior de la canasta en su punto mas alto (cañon a PITCH_MIN) + 6 u."""
    return PISO_Z + CANASTA_ALTO + 1.0 + colgado(PITCH_MIN)[0] + 6.0


def _mundo(nif, nombre):
    node = nif.nodes[nombre]
    m = M(node.transform)
    p = node.parent
    while p is not None and p.name in nif.nodes:
        m = M(p.transform) @ m
        p = p.parent
    return m


def construir(entrada, salida, extraido=EXTRAIDO, addon=ADDON, variante='guardia'):
    sys.path.insert(0, str(addon))
    from pyn.pynifly import NifFile, TransformBuf
    ch = Path(extraido) / 'meshes' / 'actors' / 'character' / 'character assets'
    ar = Path(extraido) / 'meshes' / 'armor' / 'stormcloaks'

    nif = NifFile(str(entrada)); nif.filepath = str(salida)
    if 'OPERADOR_SOPORTE' in nif.nodes:
        raise SystemExit('el NIF ya tiene OPERADOR_SOPORTE: parti del NIF sin operador')
    yaw = nif.nodes['CTRL_GIRO_360']; pitch = nif.nodes['CTRL_ELEVACION']
    marco_giro = np.linalg.inv(_mundo(nif, 'CTRL_GIRO_360'))       # raiz -> marco del giro
    marco_elev = np.linalg.inv(_mundo(nif, 'CTRL_ELEVACION'))      # raiz -> marco de la elevacion
    assert np.allclose(marco_giro[:3, :3], np.eye(3)) and abs(marco_giro[2, 3] + YAW_Z) < 1e-4, 'CTRL_GIRO_360 no es el de v22'
    assert np.allclose(marco_elev[:3, :3], np.eye(3)) and abs(marco_elev[2, 3] + PITCH_PIVOT_Z) < 1e-4, 'CTRL_ELEVACION no es el de v22'
    # La canasta: en reposo su nodo es la identidad (la DLL solo le cambia la z de la traslacion).
    nodo = nif.add_node('OPERADOR_SOPORTE', TransformBuf(), parent=yaw)

    # ---- guardia: esqueleto posado
    esq = Esqueleto(NifFile(str(ch / 'skeleton.nif')))
    # Marco de salida: reposo del esqueleto (pies en z=0, mira a +Y) -> marco de la raiz (mira a -Y, en la canasta)
    # -> marco local de CTRL_GIRO_360 (resta YAW_Z).
    G = np.eye(4)
    G[:3, :3] = np.diag([-ESCALA, -ESCALA, ESCALA])
    G[:3, 3] = [0, GUARDIA_Y, PISO_Z - YAW_Z]
    Ginv = np.linalg.inv(np.vstack([np.hstack([np.diag([-ESCALA, -ESCALA, ESCALA]), [[0], [GUARDIA_Y], [PISO_Z]]]), [0, 0, 0, 1]]))
    errores = {}
    for lado, sx in (('L', 1), ('R', -1)):
        g = np.array((sx * MANOS[0], MANOS[1], MANOS[2]), float)
        objetivo = (Ginv @ np.append(g, 1))[:3]
        polo = np.array([1.0 if lado == 'R' else -1.0, -0.35, -1.0])   # codo hacia afuera y abajo
        errores[lado] = esq.brazo(lado, objetivo, polo)

    if variante == 'bandido':
        # v33: operator of the bandit-camp posts: the vanilla bandit set (cuirass, boots, hat, gloves) on the same body
        bd = Path(extraido) / 'meshes' / 'armor' / 'bandit'
        partes = [(bd / 'bodym_0.nif', None, {}, {}), (bd / 'bootsm_0.nif', None, {}, {}), (bd / 'hatm_0.nif', None, {}, {}),
                  (bd / 'glovesm_0.nif', None, {}, {}), (ch / 'malehead.nif', None, {}, {})]
    else:
        partes = [  # (nif, shape, textura difusa, normal, orden)
            (ar / 'cuirassm_1.nif', None, {'StormCloak': r'textures\armor\stormcloaks\StormcloaksCuirassWhiterun.dds'}, {'StormCloak': r'textures\armor\stormcloaks\StormcloaksCuirassscales_n.dds'}),
            (ar / 'bootsm_1.nif', None, {}, {}),
            (ar / 'helmm_1.nif', None, {'Helmet': r'textures\armor\stormcloaks\StormcloaksHelmWhiterun.dds'}, {'Helmet': r'textures\armor\stormcloaks\StormcloaksHelm_n.dds'}),
            (ch / 'malehands_1.nif', None, {}, {}),
            (ch / 'malehead.nif', None, {}, {}),
        ]
    creadas = []
    for ruta, _, difusa, normal in partes:
        src = NifFile(str(ruta))
        for sh in src.shapes:
            p, q = piel(sh, esq, G)
            tris = [tuple(int(i) for i in t) for t in sh.tris]
            uvs = [tuple(u) for u in sh.uvs]
            nuevo = nif.createShapeFromData('Guardia_' + sh.name.replace(':', '_'), [tuple(map(float, x)) for x in p], tris, uvs,
                                            [tuple(map(float, x)) for x in q] if q is not None else None, parent=nodo)
            copiar_shader(sh, nuevo, difusa.get(sh.name), normal.get(sh.name))
            creadas.append((nuevo.name, len(p), len(tris)))

    madera = nif.shape_dict['AstraBallesta_wood']; metal = nif.shape_dict['AstraBallesta_metal']

    def en(marco, parte):
        """Pasa una pieza (coordenadas de la raiz) al marco de un nodo."""
        P, T, U, N = parte
        P2 = [tuple(map(float, (marco @ np.append(np.array(x, float), 1.0))[:3])) for x in P]
        N2 = [tuple(map(float, marco[:3, :3] @ np.array(n, float))) for n in N]
        return P2, T, U, N2

    def forma(nombre, parte, tex, padre, marco):
        P, T, U, N = en(marco, parte)
        sh = nif.createShapeFromData(nombre, P, T, U, N, parent=padre)
        copiar_shader(tex, sh, None, None)
        creadas.append((nombre, len(P), len(T)))
        return sh

    # ---- la canasta (marco de OPERADOR_SOPORTE = marco del giro en reposo)
    borde = PISO_Z + CANASTA_ALTO
    fondo = PISO_Z - PISO_GROSOR
    mx, my, mz = MANOS
    ly0, ly1 = LARGUERO_Y
    piezas = {
        'tina': ('tubo', (0.0, CANASTA_Y), fondo, borde, CANASTA_RO, CANASTA_RI, 28),
        'piso': ('c', (0, CANASTA_Y, fondo), (0, CANASTA_Y, PISO_Z), CANASTA_RI, 24),
        'larguero': ('b', (LARGUERO_X, (ly0 + ly1) / 2, PISO_Z - LARGUERO_ALTO / 2), (6.0, ly1 - ly0, LARGUERO_ALTO)),
        'yugo': ('b', (0.0, ly0 + 3.0, PISO_Z - LARGUERO_ALTO / 2), (2 * LARGUERO_X + 6.0, 6.0, LARGUERO_ALTO)),
        'parante': ('c', (LARGUERO_X - 1.5, my, PISO_Z), (LARGUERO_X - 1.5, my, mz + 2.5), 2.4, 8),
        'empunadura': ('c', (mx - 7, my, mz), (mx + 4, my, mz), 2.6, 8),
        # dos asas cortas (una por mano) desde cada parante hacia adentro: una barra entera cruzaria el pecho
        'asa': ('c', (mx - 9.0, my, mz), (LARGUERO_X + 1.0, my, mz), 1.8, 8),
        'abrazadera': ('b', ((CANASTA_RO - 1.0 + LARGUERO_X - 3.0) / 2, CANASTA_Y, PISO_Z - 3.5),
                       (LARGUERO_X - 3.0 - (CANASTA_RO - 1.0), 4.0, 4.0)),
    }
    ELEMENTOS_SOPORTE.clear(); ELEMENTOS_SOPORTE.update(piezas)

    def pieza(k, sx=1):
        t = piezas[k]
        if t[0] == 'tubo':
            return tubo(*t[1:])
        if t[0] == 'b':
            c = t[1]
            return caja((sx * c[0], c[1], c[2]), t[2])
        a, b = t[1], t[2]
        return cilindro((sx * a[0], a[1], a[2]), (sx * b[0], b[1], b[2]), t[3], t[4] if len(t) > 4 else 8)

    aros = [tubo((0.0, CANASTA_Y), z, z + h, CANASTA_RO + 1.0, CANASTA_RO - 0.3, 28)
            for z, h in ((fondo, 4.0), (PISO_Z + CANASTA_ALTO / 2 - 2.0, 4.0), (borde - 4.0, 4.0))]
    collares = [tubo((sx * GUIA_X, GUIA_Y), z0, z1, 5.5, GUIA_R + 0.8, 12)
                for sx in (1, -1) for z0, z1 in ((fondo - 0.5, PISO_Z + 2.0), (borde - 5.0, borde + 1.0))]
    ojos_b = [ojo((sx * CADENA_B[0], CADENA_B[1], CADENA_B[2] - 0.8)) for sx in (1, -1)]
    forma('Canasta_duelas', unir([pieza('tina'), pieza('piso')]), madera, nodo, marco_giro)
    forma('Canasta_bastidor', unir([pieza('larguero'), pieza('larguero', -1), pieza('yugo'), pieza('parante'), pieza('parante', -1),
                                    pieza('empunadura'), pieza('empunadura', -1)]), madera, nodo, marco_giro)
    forma('Canasta_herrajes', unir(aros + collares + ojos_b + [pieza('asa'), pieza('asa', -1), pieza('abrazadera'), pieza('abrazadera', -1)]),
          metal, nodo, marco_giro)

    # ---- cadenas: un nodo por cadena en el ojo de abajo, con +Z hacia el ojo de arriba (la DLL las reorienta)
    for side, sx in (('I', 1), ('D', -1)):
        B = np.array([sx * CADENA_B[0], CADENA_B[1], CADENA_B[2]])
        A = np.array([sx * CADENA_A[0], CADENA_A[1], CADENA_A[2]])
        tb = TransformBuf()
        tb.store(tuple(map(float, (marco_giro @ np.append(B, 1.0))[:3])), [tuple(map(float, r)) for r in rot_from_z(A - B)], (1.0, 1.0, 1.0))
        nodo_cadena = nif.add_node(f'CADENA_{side}', tb, parent=nodo)
        P, T, U, N = cadena(CADENA_L)
        sh = nif.createShapeFromData(f'CadenaForma_{side}', P, T, U, N, parent=nodo_cadena)   # distinto del nodo (sin mayusculas)
        copiar_shader(metal, sh, None, None)
        creadas.append((sh.name, len(P), len(T)))

    # ---- colgadero en el culatin (marco CTRL_ELEVACION): travesaño pasante + dos pletinas + ojos
    ax, ay, az = CADENA_A
    colgadero = [caja((0.0, ay, 106.5), (2 * (ax + 4.0), 6.0, 5.0))]
    for sx in (1, -1):
        colgadero.append(caja((sx * ax, ay, (az + 3.9 + 109.0) / 2), (3.0, 4.0, 109.0 - (az + 3.9))))
        colgadero.append(ojo((sx * ax, ay, az + 0.8)))
    forma('Colgadero_herraje', unir(colgadero), metal, pitch, marco_elev)

    # ---- guias (marco CTRL_GIRO_360): dos postes, travesaño arriba, base y brazo hasta el pedestal
    tope = guia_tope()
    postes = [cilindro((sx * GUIA_X, GUIA_Y, BASE_ALTO), (sx * GUIA_X, GUIA_Y, tope), GUIA_R, 10) for sx in (1, -1)]
    # el travesaño queda 1,5 u detras del eje de los postes: con la canasta arriba pasa a la altura de la espalda
    postes.append(caja((0.0, GUIA_Y + 1.5, tope + 3.0), (2 * GUIA_X + 10.0, 5.0, 6.0)))
    postes.append(caja((0.0, GUIA_Y, BASE_ALTO / 2), (2 * GUIA_X + 16.0, 14.0, BASE_ALTO)))
    postes.append(caja((0.0, (BRAZO_Y0 + GUIA_Y - 7.0) / 2, (1.5 + BASE_ALTO) / 2), (14.0, GUIA_Y - 7.0 - BRAZO_Y0, BASE_ALTO - 1.5)))
    zunchos = [cilindro((sx * GUIA_X, GUIA_Y, z), (sx * GUIA_X, GUIA_Y, z + 4.0), GUIA_R + 0.6, 10)
               for sx in (1, -1) for z in (BASE_ALTO, tope - 4.0)]
    forma('Guia_postes', unir(postes), madera, yaw, marco_giro)
    forma('Guia_zunchos', unir(zunchos), metal, yaw, marco_giro)

    nif.save()
    return errores, creadas


def copiar_shader(src, dst, difusa, normal):
    """Copia el shader de `src` (shape de un NIF vanilla o del propio NIF) y fija las texturas."""
    sp = src.shader.properties
    dp = dst.shader.properties
    for campo, _ in sp._fields_:
        if campo in ('shaderPropertyID', 'controllerID', 'textureSetID', 'bufType', 'nameID') or campo.startswith('_'):
            continue
        try:
            setattr(dp, campo, getattr(sp, campo))
        except Exception:
            pass
    # Face / skin / hair tint need facegen or actor tint data that a model-borne guard does not have
    # (the 'dark face' bug): plain lighting with the diffuse texture instead.
    if getattr(dp, 'bslspShaderType', 0) in (4, 5, 6):
        dp.bslspShaderType = 0
        if hasattr(dp, 'Shader_Type'):
            dp.Shader_Type = 0
    skinned_source = bool(getattr(src, 'has_skin_instance', False))
    if skinned_source:
        # The new shapes are plain (unskinned) geometry with no vertex colours. Vanilla body/armor shaders carry
        # flags that tell the renderer to expect a skin instance, a facegen tint, soft lighting maps or vertex
        # colours; with Community Shaders' TruePBR the mismatch crashed BSLightingShader::SetupMaterial
        # (crash report 2026-10-12 17:2x). Keep only the flags a static lit mesh needs.
        F1_DROP = (1 << 1) | (1 << 4) | (1 << 5) | (1 << 10) | (1 << 17) | (1 << 18) | (1 << 21) | (1 << 24)   # skinned, greyscale x2, facegen detail, eye env, hair soft, facegen tint, multi tex
        F2_DROP = (1 << 5) | (1 << 6) | (1 << 21) | (1 << 25) | (1 << 26) | (1 << 27)                        # vertex colours, glow, anisotropic, soft/rim/back lighting
        dp.Shader_Flags_1 = int(sp.Shader_Flags_1) & ~F1_DROP
        dp.Shader_Flags_2 = int(sp.Shader_Flags_2) & ~F2_DROP
    for slot, valor in src.textures.items():
        if not valor:
            continue
        if skinned_source and slot not in ('Diffuse', 'Normal'):
            continue            # no soft-lighting / specular / env slots without their flags
        dst.set_texture(slot, valor)
    if difusa:
        dst.set_texture('Diffuse', difusa)
    if normal:
        dst.set_texture('Normal', normal)
    # A shader that says 'vertex colours' must find them in the vertex stream (the gun's own shapes carry them).
    if int(dp.Shader_Flags_2) & (1 << 5):
        dst.set_colors([(1.0, 1.0, 1.0, 1.0)] * len(dst.verts))
    dst.save_shader_attributes()
    if src.has_alpha_property:
        dst.has_alpha_property = True
        ap = dst.alpha_property.properties
        sp2 = src.alpha_property.properties
        ap.flags = sp2.flags; ap.threshold = sp2.threshold
        dst.save_alpha_property()


def verificar(original, nuevo, addon=ADDON):
    """Todo lo que ya existia sigue igual (nodos, transformaciones, formas, secuencias)."""
    sys.path.insert(0, str(addon))
    from pyn.pynifly import NifFile
    a, b = NifFile(str(original)), NifFile(str(nuevo))
    faltan = [n for n in a.nodes if n not in b.nodes]
    cambian = [n for n in a.nodes if n in b.nodes and not np.allclose(M(a.nodes[n].transform), M(b.nodes[n].transform), atol=1e-4)]
    nuevos = [n for n in b.nodes if n not in a.nodes]
    return {'faltan': faltan, 'cambian': cambian, 'nuevos': nuevos,
            'formas_original': len(a.shapes), 'formas_nuevo': len(b.shapes)}


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('entrada'); ap.add_argument('salida')
    ap.add_argument('--extraido', default=str(EXTRAIDO)); ap.add_argument('--addon', default=str(ADDON))
    ap.add_argument('--bandido', action='store_true', help='v33: operador con el conjunto de bandido (puestos de campamento)')
    a = ap.parse_args()
    err, creadas = construir(a.entrada, a.salida, a.extraido, a.addon, 'bandido' if a.bandido else 'guardia')
    print('error de muneca (u):', {k: round(v, 3) for k, v in err.items()})
    for c in creadas:
        print('  forma', c)
    rep = verificar(a.entrada, a.salida, a.addon)
    print('verificacion:', rep)
    if rep['faltan'] or rep['cambian']:
        raise SystemExit('FALLA: el NIF perdio o altero nodos existentes')
