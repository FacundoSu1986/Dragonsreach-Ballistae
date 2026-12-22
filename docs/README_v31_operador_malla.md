# v31 — el operador es parte del modelo (puesto sin NPC)

Estado: **compilado y verificado por tests; no probado en el juego.**

## Por qué

Log del 2026-10-12 15:40: los dos guardias-NPC se fueron caminando ~300–400 u en 4 s. La DLL limita el movimiento a 5 u
por cuadro, no pudo traerlos de vuelta y canceló; después rechazó 240 veces ("actor outside radius151"). Mover un NPC
vivo cuadro a cuadro depende de que su IA no le gane. En v31 el guardia es **geometría del NIF**: no tiene IA.

## Qué cambió

- `ballesta_guardia.nif` (generado con `scripts/build_operador_malla.py`, sobre el NIF v22):
  - nodo nuevo `OPERADOR_SOPORTE`, hijo de `CTRL_GIRO_360` → gira con la ballesta por construcción;
  - guardia de Carrera Blanca (cuera/botas/yelmo Stormcloak con textura Whiterun, manos y cabeza vanilla), a 151 u del eje,
    muñecas en las empuñaduras de `guardGrip`;
  - soporte solidario: placa bajo los pies, brazo radial, travesaño, dos postes y dos barras hasta las empuñaduras.
    Todo está por detrás del radio 143,8 del arco del culatín, así que al cabecear ±30° no se atraviesa.
  - Se edita **en sitio con nifly** (sin round-trip de Blender): `ProjectileNode`, `AstraSightCameraNode`, `OperatorNode`,
    secuencias Fire/Reset y colisión quedan iguales (`verificar()` y `scripts/verify_resources_v30.py::verify_post_nif`).
  - Texturas: solo rutas vanilla; no se distribuye ninguna. Los shaders de piel/cara/pelo con tinte pasan a iluminación
    normal (sin facegen no hay tinte).
- DLL (`GuardRuntime::tickPosts`): si el NIF de 0xB70/0xB80 tiene `OPERADOR_SOPORTE`, la DLL maneja el puesto sola:
  elige blanco, gira/cabecea los nodos y dispara. No usa OAR, paquete ni clip. `begin()` (camino con NPC) rechaza esos
  cañones. El NPC operador (0xB71/0xB81) se **deshabilita** en runtime, así que sirve también para saves anteriores.
- El proyectil se acredita a un guardia del pueblo cargado (el motor exige un Actor como tirador). Si no hay ninguno
  cargado el disparo se rechaza con `no loaded town guard to credit the shot to`.
- Corrección independiente (v29.3): el recorrido de actores cortaba a los 512 *visitados*; en Whiterun se visitan ~2100 y
  la lista de blancos quedaba vacía. Ahora el tope es `GuardActorScanCap=4096` (los 256 candidatos siguen).
- La ballesta vuelve a pitch 0 cuando no hay blanco (con el cañón depresionado el rayo de visión partía dentro de la
  geometría propia y nunca recuperaba la vista).

## Límites conocidos

- El guardia es un maniquí: no reacciona, no muere, no se le puede hablar ni robar.
- Las empuñaduras del soporte son fijas; el culatín de la ballesta se mueve con el cabeceo. En reposo (pitch 0) coinciden.
- El guardia no tiene colisión (el jugador lo atraviesa).
- Con el cañón depresionado a ≈ −24° el rayo de visión aún choca cerca del cañón (geometría sin referencia). El log
  `guard v29.3 diag ... hitLocal=` dice dónde; si persiste, hay que bajar `GuardPitchMin` o recortar esa colisión.
  Causa probable: la baranda delantera del voladizo v15, a ~200 u del eje. Los voladizos v31
  (`docs/README_v31_voladizos.md`) no tienen nada delante de la ballesta: el sector completo (±60° / −30…+30°) queda
  libre de colisión propia, medido sobre la geometría exportada. Falta confirmarlo en el juego.

## v31.3 — más ángulo hacia abajo (log del 2026-10-12 19:3x)

Los blancos reales (el jugador en el camino, actores en la llanura) estaban a −35…−45° de la torre y la DLL limitaba a
−30°: los cañones apuntaban, se quedaban en −30,00 y no podían disparar. Cambios:

- `GuardPitchMin` −30 → **−42** (la geometría del pedestal toca a −45; a −42 quedan 6 u). El detalle y los números de la
  plataforma están en `docs/README_v31_voladizos.md`.
- Enlaces telescópicos: el poste sube de z = 56 a 88 u del suelo (`LINK_POST`, y `links` en `GuardRuntime.cpp`); vástago
  69 u, manguito −40…+60 u. Con el cabeceo −42…+30° la distancia soporte–poste va de 32 a 126 u y el vástago sigue
  entrando en el manguito en todo el recorrido (`test_links_stay_telescopic_over_the_whole_pitch_range`).
- El resto del NIF es igual (verificado forma por forma contra la versión anterior).

## v31.4 — el guardia sobre una tarima

El nodo `OPERADOR_SOPORTE` ya no es la identidad: está trasladado **(0, +8, +40)** respecto de `CTRL_GIRO_360`. Guardia,
placa, postes, barras, manivela y enlaces cuelgan de él con las coordenadas de siempre; un tambor de madera con aros de
hierro (dentro de `Soporte_placa` y `Soporte_aro`, sin formas nuevas) lo une con la cubierta. La DLL no cambia salvo la z
del poste de los enlaces en el marco del soporte (88 − 40): `aimLinks` ya mide el soporte de la ballesta a través de la
matriz de mundo del nodo. Detalle y medidas en `docs/README_v31_voladizos.md`.

## Log nuevo

`guard v31 post acquired`, `guard v31 post holding`, cada 2 s `guard v31 post gun=… status yaw pitch target reference hunted`,
y `guard v31 post shot refused … reason=` cuando una validación de seguridad frena el tiro.

## Regenerar el NIF

```
python scripts/bajar_ballesta.py mod/meshes/AstraAsedio/ballesta.nif <v22.nif>     # NIF bajo (v22)
python scripts/build_operador_malla.py <v22.nif> mod/meshes/AstraAsedio/ballesta_guardia.nif
```

Requiere PyNifly (addon de Blender 4.4) y los NIF extraídos de `config.json["extracted"]`.
