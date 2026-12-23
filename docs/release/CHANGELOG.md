# Changelog

## 1.0.1

Script-only update: `AstraAsedioActi` is the only file of the mod that changes. A 1.0.0 save can continue.

### Fixed
* The Western Watchtower ballista could ignore you after the game was closed and opened again. It stayed that way until
  the new session had run for as long as the one before, or until you left the area and came back.
* Activating the ballista while sneaking did nothing and blocked it for 24 seconds. It now mounts as usual.
* The README said that you could take over a tower ballista. You cannot: they belong to their crew.

## 1.0.0 — Dragonsreach Ballistae

First public release under the new name (formerly *Astra Asedio*, internal revisions up to v33).

### New
* Guard ballista above the Whiterun main gate.
* Bandit ballistae at White River Watch, Halted Stream Camp and Silent Moons Camp; they shoot the player on sight while
  bandits of that camp are alive nearby.
* Whiterun wall towers are crewed by a guard riding in a hanging basket that moves with the ballista.
* Mounted dragon fights: attackers stay on the mounted player, the dragon lands on open ground in front of the
  Western Watchtower ballista, and the vanilla enemy health bar shows the dragon while mounted.

### Changed
* Two main files: runtime 1.6.1170 (tested) and runtime 1.7.104 (experimental, untested in game; GPL-3.0 build of the
  SKSE plugin with full Corresponding Source).
* Renamed to *Dragonsreach Ballistae*; plugin files renamed.
* All five plugins are ESL-flagged and use no full load-order slot.
* All in-game text is in English (item names, on-screen hints and plugin descriptions).
* The QA test interior and its navmesh info-map override were removed from the main plugin (better compatibility with
  navmesh mods).

### Fixed
* Script error spam while mounted (the player was asked to start combat, which the engine refuses).
* The dragon's own quest landing marker is restored when the player dismounts.
* Lower CPU use of the guard posts in busy cities; much smaller SKSE log.
* A cleared bandit camp no longer keeps firing because of bandits elsewhere.
* A guard post no longer fights the player for a tower ballista the player is using.

### Upgrading
Start a new game. Saves made with *Astra Asedio* are not supported (renamed, ESL-flagged plugins).
