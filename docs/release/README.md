# Dragonsreach Ballistae 1.0.1

Heavy siege ballistae for Whiterun Hold, built to fight dragons.

Dragonsreach was raised to hold the dragon Numinex. This mod gives Whiterun Hold the weapons to match: a ballista you can
man yourself at the Western Watchtower, guard-crewed ballistae on the Whiterun walls and over the main gate, and bandit
ballistae defending three camps of the hold.

> **Game version:** Skyrim SE/AE **1.6.1170** (Steam) with SKSE **2.2.6** or **2.2.8**. Version 1.0.1 is made for this
> runtime only, and the SKSE plugin `AstraSight.dll` refuses to load on any other.

## Features

* **Player ballista at the Western Watchtower.** Activate it to mount. A native first-person sight (SKSE) aims with the
  mouse; arrow keys fine-tune the aim. Attack fires; Sprint toggles single shot / held repeat; Activate dismounts.
  Each shot costs one steel bolt.
* **Dragon fights while mounted (The First Dragon / Mirmulnir and any dragon).** The dragon keeps fighting you instead
  of flying off, lands on open ground in front of the ballista, and its health bar is shown on the vanilla enemy meter
  while you are mounted. On dismount every change to the dragon is given back (its quest landing marker and flight).
* **Whiterun wall towers.** Two ballistae on cantilevered platforms outside the walls, crewed by a guard who rides in
  a hanging basket. They shoot hostile creatures and actors fighting the guards. They follow the player with their
  sights but fire at the player only while the town guards are fighting the player. These ballistae belong to their
  crew: the player cannot man them.
* **Whiterun gate post.** A third guard ballista above the main gate, same rules as the towers.
* **Bandit camp ballistae.** White River Watch, Halted Stream Camp and Silent Moons Camp each have a ballista that
  shoots the player on sight while bandits of that camp are alive nearby. A cleared camp's ballista goes quiet.
* **Light footprint.** All five plugins are ESL-flagged (`.esp` with the light flag): they use no full load-order slot.

## Requirements

* Skyrim Special Edition / Anniversary Edition, Steam, **runtime 1.6.1170**. Other runtimes, GOG, VR and Game Pass are
  not supported. Dawnguard is a master (included in SE/AE).
* [SKSE64](https://skse.silverlock.org/) **2.2.6** or **2.2.8** — launch the game through SKSE.
* [Address Library for SKSE Plugins](https://www.nexusmods.com/skyrimspecialedition/mods/32444) for runtime
  1.6.1170.
* [Open Animation Replacer](https://www.nexusmods.com/skyrimspecialedition/mods/92109) (the tested configuration).
* [Microsoft Visual C++ 2015-2022 x64 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist)
  (current version).

SkyUI, PapyrusUtil and other frameworks are not required. Keyboard and mouse are required (no gamepad sight support).

## Installation

Install with Mod Organizer 2 or Vortex; the archive has a Data-root layout. Enable all five plugins (LOOT sorts them):

```
DragonsreachBallistae.esp
DragonsreachBallistae_Watchtower.esp
DragonsreachBallistae_WhiterunTowers.esp
DragonsreachBallistae_GuardAnims.esp
DragonsreachBallistae_Outposts.esp
```

## Updating and uninstalling — read this

* **From 1.0.0 to 1.0.1** you can keep your save: only one script changed, no plugin, mesh or DLL. Dismount the
  ballista and save before you update.
* **Start a new game** when installing for the first time, and when coming from *Astra Asedio* (the previous name of this mod): the
  plugins were renamed and ESL-flagged, so references in older saves do not carry over. Doing either in the middle of a
  playthrough can leave platforms missing or ballistae misbehaving.
* **Do not uninstall mid-playthrough.** Scripts, persistent references and placed objects stay in the save. To remove
  the mod, load a save made before it was installed.
* Dismount the ballista before saving if you can (a save made while mounted is cleaned up on load).

## Compatibility

* **Camera mods** (Improved Camera, SmoothCam, True Directional Movement...) may conflict with the first-person sight.
* **HUD replacers**: the dragon health bar drives the vanilla enemy meter; with a replaced HUD it is simply not shown.
* **Places edited**: the Whiterun walls and the area in front of the main gate, the terrain around the Western
  Watchtower, White River Watch, Halted Stream Camp and Silent Moons Camp. City, landscape or camp overhauls touching
  the same spots may clip with the platforms. No navmesh is edited.
* **Worldspace records**: the plugins carry copies of the Tamriel worldspace and persistent-cell headers (as Update.esm
  has them). Let LOOT sort; mods that change worldspace-wide settings should load after this mod.
* **Difficulty**: bandit ballistae hit hard and fire every few seconds. At low level and high difficulty they can be
  deadly — approach the camps with care.

## Troubleshooting

The SKSE plugin writes `Documents\My Games\Skyrim Special Edition\SKSE\AstraSight.log`. The first lines name the
installed build. When reporting a problem, give your game, SKSE and mod versions, the ballista and the steps, and attach
the relevant log lines (remove personal paths).

The scripts and the SKSE plugin keep their internal *Astra* names (`AstraAsedio*.pex`, `AstraSight.dll`); this is
expected and does not mean an old version is installed.

## Credits and licenses

* Author: FacundoSu1986. Code, guard animations and documentation were generated with AI tools under the author's
  direction; no third-party assets were downloaded.
* Bethesda Game Studios — Skyrim and the vanilla meshes, textures, animations and records the mod builds on. Only
  vanilla textures are referenced; none are redistributed.
* CommonLibSSE-NG, spdlog, fmt and rapidcsv — their upstream authors; license texts are in `Licenses/`. The SKSE plugin
  is built against CommonLibSSE-NG from https://github.com/CharmedBaryon/CommonLibSSE-NG at commit
  `b93280e832f263dbef44e44cbe2936622a02f91a`, distributed under the MIT license (the text shipped in `Licenses/`).
* Open Animation Replacer by Ersh (API used for the guard animation set).

Papyrus sources are included under `Source/Scripts`.
