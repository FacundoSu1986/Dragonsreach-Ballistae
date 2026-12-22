# v31 — voladizos rediseñados: ballesta en la punta, sin baranda delante, estética nórdica

Estado: **construido y verificado fuera del juego; no probado en el juego.**

## Por qué

Los voladizos de v15 eran losas planas con una baranda baja alrededor. La baranda de enfrente (una empalizada de 12 × 48 u a
~200 u del eje de la ballesta) topaba el cañón: con la ballesta bajando solo se podía depresionar ≈ −21° al centro y ≈ −15° a
60° de giro. Contadas sobre la misma rejilla (giro −60…60° cada 5°, cabeceo −30…30° cada 3°), **112 de 525 poses
estaban bloqueadas** en cada torre: contra un blanco más bajo el cañón no podía bajar y el rayo de visión o el virote
partían dentro de la madera propia (`target not visible from the muzzle`, `path blocked before the target`).

### Segunda pasada (v31.3, log del 2026-10-12 19:3x)

La primera proa (radio 222 u) ya no estorbaba a −30°, pero el log mostró que los blancos están **mucho más abajo**: el
jugador a −35…−39° de la torre este (`desiredPitch=-37.49`, `-36.18`, `-38.60`…), otros actores a −44°, y la DLL
limitaba el cabeceo a −30°. Los cañones apuntaban, se quedaban clavados en −30,00° y no disparaban.

Medido sobre los NIF (`scripts/verify_gun_sweep_v31.py`, `tests/test_v31_voladizos.py`):

| Quién limita | Dónde |
|---|---|
| La DLL (`GuardPitchMin`) | −30° → ahora **−42°** |
| La cubierta | con proa de radio 222 el virote sale por debajo del borde pasado ≈ −33° |
| El propio pedestal | las patas delanteras de la ballesta empiezan a tocarse a **−45°** (a −42° quedan a 6 u) |

Adelantar la ballesta ayuda por una sola razón: que no haya cubierta delante del cañón. Como el guardia gira con el cañón y
el borde tiene que quedar a la misma distancia en todo el sector, la solución es una **proa-collar** (radio 114 u, justo
fuera de las patas del pedestal a r = 92) en vez de mover la ballesta: así la posición del cañón en el mundo, y con ella el
ángulo que necesita cada blanco, no cambia.

## Qué cambió

Geometría propia en `scripts/platforms_v31_geometry.py` (Python puro, unidades locales de la plataforma):

| Pieza | Qué es |
|---|---|
| **Proa-collar** | cubierta concéntrica con la ballesta, radio 114 u: un anillo de 12 tablas en abanico y un borde de 16 vigas que sobresale 1,5 u. Todas las direcciones del sector ±60° encuentran el mismo borde a la misma distancia, **sin baranda, sin escalón y sin viga** sobre él. A −42° el conjunto del cañón pasa ≥ 8 u por encima del borde. |
| **Cubierta trasera** | rectángulo con tablones a lo largo de y, barandas laterales de postes cuadrados y baranda trasera con el hueco de la puerta. Pasarelas, escalera y puente de acceso: **idénticos a v15** (misma ruta de navegación). Las alas delante del eje terminan en una baranda corta (x ≥ 180 u, fuera del alcance del arco). |
| **Remates** | poste de 150 u en cada esquina con tejadillo de hastiales cruzados (la silueta nórdica de las casas de Whiterun) y una barra de la que cuelga un estandarte. |
| **Decorado vanilla** | estandartes de Carrera Blanca (`CityBannerWhiterun01Inside`, congelados en reposo), escudos nórdicos (`WRIntShield01–07`) en la cara exterior de las barandas laterales y la interior de las traseras, dos braseros de hierro (`WRBrazier01`) y barriles (`Barrel01`) en las esquinas traseras, fuera del barrido del guardia. |
| **Estructura inferior** | vigas y puntales bajo la proa y el cuerpo, anclados a la pared como antes (`reports/v15_platform_support_refs.json`). |

Texturas: solo las tres vanilla de siempre (`StockadeWood01`, `StockadePlanks01`, `StockadeExtra01`) y las de los
objetos copiados, **por referencia**. El addon no distribuye ninguna textura ni malla de Bethesda.

Cifras (este / oeste): 282 / 256 partes propias, 3116 / 2576 caras, 44 / 36 sólidos de colisión Havok,
22 / 22 elementos decorativos; NIF de 770 KB / 728 KB (v15: 199 / 148 KB).

Vistas previas sin texturas (Blender no resuelve los DDS vanilla), con la proa-collar y el guardia sobre la tarima:
en reposo `renders/v31_voladizo_este_front34.png`, `renders/v31_voladizo_oeste_front34.png`,
`renders/v31_voladizo_este_top.png`; con el cañón a −42° `renders/v313_pose_este_menos42.png` y
`renders/v314_pose_este_menos42_lateral.png`; giro 45° / −35° `renders/v313_pose_oeste_giro45.png` y
`renders/v313_oeste_cenital.png`.

## La ballesta, a −42°

- **DLL**: `GuardPitchMin=-42` (`native/include/Astra/GuardPolicy.h`, `native/tests/guard_aim_tests.cpp` cubre el caso
  del log: blanco a −37,5° resuelto, blanco a −53° rechazado).
- **Enlaces telescópicos** del soporte del guardia (`ballesta_guardia.nif`, `scripts/build_operador_malla.py`): con el
  rango −42…+30° la distancia entre el soporte de la ballesta y el poste va de 32 a 126 u. El poste de enlace está a
  z = **88** u del suelo (antes 56; también en `GuardRuntime.cpp`, `links`), el vástago mide 69 u y el manguito cubre
  −40…+60 u: el vástago queda siempre dentro del manguito, con ~3 u de holgura en cada extremo. Un test recalcula la
  longitud sobre todo el rango (`tests/test_v31_operador_malla.py`).
- Los barriles de la torre este se corrieron a (−110, y_r−30): por fuera del radio (216 u) que barre la punta del enlace.

## El guardia sobre una tarima (v31.4)

Pedido: *"que la base de apoyo de los pies suba un poco más con el guardia, así queda muy feo"*. Con el cañón a −42° el
culatín sube ~100 u y el guardia, con la placa a ras de la cubierta como una moneda, quedaba "en el piso".

- Todo el nodo `OPERADOR_SOPORTE` (guardia, placa, postes, barras, manivela, enlaces) está **40 u más arriba y 8 u más
  atrás** (`SOPORTE_ELEVACION`, `SOPORTE_ATRAS`). Es la traslación del nodo: la DLL no cambia salvo la z del poste del
  enlace en su propio marco (88 − 40).
- Debajo, un **tambor de madera** de 29 u de radio con tres aros de hierro llega hasta la cubierta; la placa lo tapa
  con 3 u de vuelo. El brazo sigue a ras de la cubierta, del pedestal al tambor.
- La placa se retrasó dentro del soporte (centro a 153 u del eje): su borde delantero queda a r ≥ 147 u del pivote,
  fuera del círculo de r = 143,8 u que barre la parte de atrás del culatín hasta +30°. Medido: el culatín queda a ≥ 4 u de
  la placa y del aro en todo el recorrido (con 40 u de elevación y sin mover la placa llegaba a tocarla a +27°).
- Los 8 u de retranqueo sacan el pecho y la manija del arco del culatín: la penetración máxima de la parte de atrás
  del cañón en el cuerpo del guardia pasa de 3,6 u a ≤ 1,6 u (solo los dedos, de −15° a −12°).
- Sigue siendo una malla sin colisión: el jugador atraviesa tambor y guardia.
- Barrido de los conjuntos giratorios: ≥ 5 u de distancia a barandas, remates, braseros y barriles en todo giro
  (`test_the_guard_assembly_keeps_its_distance_from_props_and_rails`).

## Cómo se comprobó (todo reproducible, sin motor)

| Comprobación | Resultado | Dónde |
|---|---|---|
| Cañón y virote libres en todo el sector (625 poses: giro ±60° cada 5°, cabeceo −42…+30° cada 3°, virote 700 u con caída, radio del cañón 9 u) | **0 bloqueadas** en las dos torres | `scripts/verify_firing_envelope_v31.py` |
| Conjunto giratorio completo (cañón, arco, mesa, guardia, soporte, enlaces) contra todos los sólidos y los decorados (400 poses); lo que cabecea debe quedar ≥ 2,5 u por fuera | **0 conflictos**; el margen real a −42° es ≈ 9 u | `scripts/verify_gun_sweep_v31.py` |
| La malla Havok exportada ocupa exactamente la extensión de los sólidos (escala 1/69,99125) | igual (±0,5 u) | `tests/test_v31_voladizos.py` |
| Cada vértice visible cae dentro del `OBND` del STAT que lo usa | sí | `scripts/build_voladizos_v31.py`, test |
| El NIF conserva nodos, colisión (`bhkRigidBody` + MOPP + malla comprimida), `BSXFlags`; solo se agregan 5 formas `Decor_*` | sí | `verify_resources_v30.verify_voladizo_nif` |
| Ningún shader estático lleva el flag *Skinned*; ningún tipo de shader necesita datos de actor | sí | ídem |
| El ESP cambia solo el subrecord `OBND` de `0x04000B60/B61` | sí (mismo conjunto y orden de registros) | `scripts/patch_voladizo_bounds_v31.py`, `verify_resources_v30.verify_city` |
| La rejilla que se barre es la de la DLL (`GuardYawLimit=60`, `GuardPitchMin/Max=−42/30`) | sí | `tests/test_v31_voladizos.py` |

Margen: con cabeceo −42…+30° el cañón y el virote quedan libres de colisión propia hasta **±85° de giro** en las dos
torres (a ±90° el virote da contra el remate y la baranda del ala). El tope actual de ±60° lo pone la DLL, no la
plataforma; ampliarlo es un cambio de `GuardYawLimit` (y de la lista de blancos), no de geometría.

## ESP

Solo cambia el `OBND` de los STAT `AstraVoladizoEste/Oeste` (`0x04000B60/B61`):
`(−280,−740,−335, 280,30,130)` → `(−312,−740,−335, 312,30,280)`, porque la malla nueva es más alta (remates a +275 u) y
más ancha. FormID, EDID, MODL, flags y colocación no cambian: sirve sobre partidas existentes. La proa-collar quedó
dentro de ese volumen (y mínimo −614 u frente a −740), así que no hizo falta tocar el ESP otra vez.

## Límites conocidos

- Los escudos, estandartes, tejadillos de los remates y vigas bajas **no tienen colisión** (el jugador los atraviesa);
  sí la tienen cubierta, rim, barandas, postes, remates (poste), braseros y barriles (columna simple).
- Los estandartes son estáticos (el vanilla es una malla con huesos animados; aquí se congela en reposo).
- Los braseros son la cesta de hierro sin llama ni luz: la llama vanilla es un objeto aparte.
- −42° es el tope de la geometría del pedestal (toca a −45°). Blancos más bajos (al pie de la torre, > 42° bajo el cañón)
  siguen sin poder alcanzarse; la ballesta los sigue con la mira pero no dispara.
- La proa es pequeña: delante de la ballesta ya no hay cubierta por la que caminar.
- Un jugador que corre se mueve ≈ 100–200 u/s y el virote tarda ≈ 0,4 s en llegar: el cañón apunta a donde está, no a
  donde estará (no hay predicción de movimiento). Con ángulo suficiente acierta a un jugador quieto o que avanza en línea.
- Sin comprobar en el motor (render, sombras, `bhkMoppBvTreeShape` en la ruta de navegación).

## Regenerar

```
python scripts/build_voladizos_v31.py            # construye y verifica en build/voladizos_v31 (no toca el repo)
python scripts/build_voladizos_v31.py --install  # copia los NIF a addons/ y parchea el OBND del ESP; guarda source/*.blend
```

Requiere Blender 4.4 con PyNifly y las mallas vanilla extraídas (`config.json["extracted"]`).
Las piezas sueltas: `build_platforms_v31.py` (Blender, geometría + Havok), `decorate_platforms_v31.py` (nifly, decorado
vanilla), `patch_voladizo_bounds_v31.py` (OBND). El NIF de la ballesta se regenera aparte:

```
python scripts/bajar_ballesta.py mod/meshes/AstraAsedio/ballesta.nif <v22.nif>
python scripts/build_operador_malla.py <v22.nif> mod/meshes/AstraAsedio/ballesta_guardia.nif
```

## Probar

1. Con el juego cerrado, instalar `AstraSight.dll`, `meshes/AstraAsedio/ballesta_guardia.nif` y
   `meshes/AstraAsedio/voladizo_{este,oeste}.nif` en el mod de MO2 (el ESP no cambia en esta pasada).
2. Carrera Blanca, torres de la puerta: la ballesta queda en la punta de una proa pequeña, sin baranda delante.
3. Pararse en el camino frente a la muralla con las torres hostiles: `desiredPitch` en el log ya no debe quedar fijo en
   −30,00 y debe aparecer `guard real projectile … pitch=-3x` (antes no había ninguno por debajo de −28).
4. El cañón debe bajar sin entrar en la madera ni en las patas del pedestal, y el enlace telescópico (barras a los lados
   del guardia) debe seguir conectado en todo el recorrido.
