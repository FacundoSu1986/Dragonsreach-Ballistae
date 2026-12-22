"""v33 rename: the mod is "Dragonsreach Ballistae" (ES: "Balistas de Cuenca del Dragón"), formerly "Astra Asedio".

Dragonsreach (Cuenca del Dragón, official Spanish string of the game) is the Whiterun palace built to hold the dragon
Numinex: anti-dragon ballistae guarding the hold fit the lore. This table is the single list of shipped plugin names.
Every place that names a plugin -- the DLL lookups, the Papyrus GetFormFromFile calls, the OAR conditions, the SEQ
files, the masters of the dependent plugins and the v33 build/verify scripts -- must use these names; the plugin is
found by NAME at runtime, so a path left with the old name silently resolves to nothing.

Past releases (package_v12..v30, verify_v13..v30, the dist/*.zip archives) keep their historical names on purpose.
"""
RENAMED = {
    'AstraAsedio.esp': 'DragonsreachBallistae.esp',
    'AstraAsedio_Atalaya.esp': 'DragonsreachBallistae_Watchtower.esp',
    'AstraAsedio_WhiterunTorres.esp': 'DragonsreachBallistae_WhiterunTowers.esp',
    'AstraAsedio_GuardAnim.esp': 'DragonsreachBallistae_GuardAnims.esp',
    'AstraAsedio_Puestos.esp': 'DragonsreachBallistae_Outposts.esp',
}
MAIN = 'mod/' + RENAMED['AstraAsedio.esp']
WATCHTOWER = 'addons/Atalaya/' + RENAMED['AstraAsedio_Atalaya.esp']
TOWERS = 'addons/WhiterunTorres/' + RENAMED['AstraAsedio_WhiterunTorres.esp']
GUARD_ANIMS = 'addons/GuardAnim/' + RENAMED['AstraAsedio_GuardAnim.esp']
OUTPOSTS = 'addons/Puestos/' + RENAMED['AstraAsedio_Puestos.esp']
SHIPPED = (MAIN, WATCHTOWER, TOWERS, GUARD_ANIMS, OUTPOSTS)
# SEQ files are named after their plugin (Start Game Enabled quests).
SEQ = {'mod/seq/AstraAsedio.seq': 'mod/seq/DragonsreachBallistae.seq',
       'addons/GuardAnim/seq/AstraAsedio_GuardAnim.seq': 'addons/GuardAnim/seq/DragonsreachBallistae_GuardAnims.seq'}
