# v32: el guardia en una canasta colgante y el virote con su inclinación

Estado: **compilado y verificado sin motor (geometría y tests); no probado en el juego.**

## Por qué

Prueba del 2026-10-14 con v31.4:

- "mi idea del guardia aún no se cumple, debería estar como en una canasta que se mueva solidaria a la ballesta tipo
  sidecar pero que lo mantenga vertical al guardia … más coherente con físicas de la realidad". En v31.x el guardia
  estaba fijo sobre una tarima y la ballesta lo "tocaba" con enlaces telescópicos; no subía ni bajaba con ella.
- "los proyectiles estaban como desviados de la trayectoria, como que rebotaban en el piso de la ballesta y cambiaban
  la dirección".

## La canasta

![reposo](../renders/v32_canasta_reposo_lateral.png)
![cañón a −42°](../renders/v32_canasta_menos42_lateral.png)

Mecanismo, todo con piezas que existirían en un taller real:

- **Colgadero** (hierro, bajo `CTRL_ELEVACION`): un travesaño pasante en el culatín y dos pletinas que bajan hasta un
  ojo a cada lado, en (±42, 143, 82). Se mueve con el cabeceo.
- **Dos cadenas** (`CADENA_I`, `CADENA_D`): del ojo del colgadero al ojo de la punta delantera del bastidor de la
  canasta. Siempre tensas: la canasta cuelga de ellas.
- **La canasta** (`OPERADOR_SOPORTE`): una tina de madera con tres aros de hierro, el bastidor (dos largueros y un
  yugo), dos parantes con asas, y el guardia de pie adentro con las manos en las asas.
- **Dos guías** (postes de madera fijos al giro, bajo `CTRL_GIRO_360`): pasan por el piso y por dos collares del aro
  superior de la tina, detrás del guardia. No dejan que la canasta pendule.

Cuando el cañón baja, el culatín sube y las cadenas levantan la canasta por las guías. Cuando el cañón sube, la canasta
baja por su propio peso. Gira con la ballesta porque las guías y la canasta cuelgan del nodo de giro. El guardia queda
siempre vertical: la canasta solo se traslada en z.

| cabeceo | canasta | inclinación de la cadena |
|---|---|---|
| −42° | +107,6 u (piso a 156 u de la cubierta) | 25° |
| −30° | +76,2 u | 3° |
| 0° | 0 (piso a 48,6 u, como la tarima de v31.4) | 0° |
| +15° | −32,6 u (piso a 16 u) | 26° |

### Por qué guías y no un péndulo libre

La primera idea, una canasta colgada libre de una barra en la cola, se probó numéricamente contra la malla real del
culatín (`scripts/verify_canasta_v32.py` y un barrido de posiciones del eje). Visto desde la ballesta, un péndulo se
hamaca 42° hacia adelante cuando el cañón baja a −42°, y se mete en la parte baja de la cola (y 100–150, z 77–135).
Esto pasa con cualquier eje hasta ≈ 250 u del pivote. Con las guías, la canasta queda siempre detrás de y = 151,5, y el
culatín nunca pasa de y = 150,5, que es el radio máximo de su parte trasera alrededor del pivote. Solo las cadenas y
la punta del bastidor entran en esa zona, siempre por debajo del ojo del colgadero.

### Elevación máxima: +15° (antes +30°)

Al subir el cañón, la cola baja y la canasta con ella. A +16° el piso queda a menos de 1,5 u de la base de las guías;
a +15° queda a ≥ 2,3 u. `GuardPitchMax=15`. En todos los logs hasta ahora (12 y 14 de octubre) los blancos estaban
por debajo de la ballesta.

## El virote

Hasta v31.4 el proyectil se lanzaba con `angleX = 0`, o sea "acostado", y solo después la DLL le escribía la velocidad
hacia abajo. El motor recalcula la velocidad desde esa orientación al inicializar el 3D del proyectil. Eso explica un
virote que sale hacia abajo y a los pocos cuadros sigue derecho, como si rebotara. Ahora se lanza con
`angleX = −asin(bore.z)`, la misma convención del disparo del jugador (`FastShotRuntime.cpp`), que ya está probada en el
juego. El log `guard real projectile` agrega `angleX=` y aparece una línea nueva por disparo de los puestos:

```
guard flight sample gun=… stage=0|1|2 t=0.05|0.25|0.5 travelled=… offArc=… velocity=(…) speed=… dirZ=… boreZ=…
```

`offArc` es la distancia entre donde está el virote y donde debería estar sobre el arco de lanzamiento. Si queda en
pocas unidades y `dirZ` sigue a `boreZ`, el desvío está resuelto.

## Cambios

- `scripts/build_operador_malla.py`: reescrito para v32 (constantes `GUARDIA_Y`, `PISO_Z`, `CANASTA_*`, `CADENA_*`,
  `GUIA_*`; `colgado(pitch)` es exactamente lo que hace la DLL). El guardia se posa igual que en v31, con las muñecas en
  las asas. Ya no hay tarima, postes, manivela ni enlaces telescópicos.
- `GuardRuntime.cpp`: `hangBasket()` reemplaza a `aimLinks()`. Cada cuadro toma el ojo del colgadero desde la
  transformación local del nodo de elevación, coloca la canasta para que su ojo cuelgue exactamente a la longitud de la
  cadena, y reorienta las dos cadenas. Un NIF sin cadenas (v31.x) deja su soporte como está. También cambian el
  lanzamiento con inclinación y las muestras de vuelo.
- `GuardPolicy.h`: `GuardPitchMax` 30 → 15.
- Verificadores: `verify_canasta_v32.py` (nuevo), `verify_gun_sweep_v31.py` (mueve la canasta y las cadenas con el
  cabeceo), `verify_firing_envelope_v31.py` (sector −42…+15), `verify_resources_v30.py` y `verify_torreta_baja_v22.py`
  (3 nodos y 14 formas nuevas).

## Cómo se comprobó

| Comprobación | Resultado |
|---|---|
| Canasta vs culatín (con colgadero), de −42° a +15° cada 1° | ≥ 7,0 u |
| Cadenas vs culatín / vs canasta (fuera de sus ojos) | ≥ 3,4 u / ≥ 3,8 u; largo constante 31,4 u |
| Canasta vs guías (salvo piso y collares, que las abrazan) | ≥ 2,3 u |
| Canasta vs cubierta, mesa giratoria y base del pedestal (giro ±60°) | ≥ 10 u / > 12 u / > 12 u |
| Guardia vs pared, bastidor y herrajes de la tina | ≥ 2,4 u |
| A +16° el chequeo falla (prueba de que puede fallar) | falla `basket-guide` |
| Conjunto giratorio contra los bastiones (325 poses) | 0 conflictos, radio máx. 212 u (antes 216), ≥ 6 u a los adornos |
| Cañón y virote libres en el sector −42…+15 (500 poses) | 0 bloqueadas |
| Fórmula de la DLL (constantes leídas del .cpp) = `colgado()` | igual en todo el rango |
| Tests nativos | 18/18 |
| Suite Python | sin fallas nuevas frente a HEAD |

## Límites conocidos

- Sigue siendo malla sin colisión: el jugador atraviesa la canasta, las guías y al guardia.
- A −42° la canasta queda 107 u más arriba y el guardia "vuela" por encima del parapeto. Es lo que se buscaba: el
  guardia acompaña la cola de la ballesta.
- Las guías miden 215 u y con la ballesta en reposo sobresalen por encima del guardia, como un pórtico.
- Los blancos por encima de +15° (voladores) ya no se pueden alcanzar.
- No hay predicción de movimiento (igual que en v31).

## Probar

1. Con el juego cerrado, instalar `SKSE/Plugins/AstraSight.dll` y `meshes/AstraAsedio/ballesta_guardia.nif` en el mod
   de MO2. El ESP no cambia.
2. Carrera Blanca, torres de la puerta. En reposo el guardia está en la tina, a la altura de la tarima de v31.4.
3. Con las torres hostiles, ponerse en el camino: al bajar el cañón la canasta debe subir por las guías, sin
   atravesar nada, y las cadenas deben seguir unidas a la cola.
4. En el log, cada disparo debe tener tres `guard flight sample` con `offArc` chico.

## Regenerar

```
python scripts/bajar_ballesta.py mod/meshes/AstraAsedio/ballesta.nif <v22.nif>
python scripts/build_operador_malla.py <v22.nif> mod/meshes/AstraAsedio/ballesta_guardia.nif
python scripts/verify_canasta_v32.py
python scripts/verify_gun_sweep_v31.py
```
