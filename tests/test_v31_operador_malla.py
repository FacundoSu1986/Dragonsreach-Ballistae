"""v31/v32: the operator is part of the gun model ("post"), no NPC on the mount; since v32 he rides a hanging basket.

Why these checks exist: the 2026-10-12 15:40 log showed both NPC operators walking ~300-400 u off the
grips in 4 s and the lease never recovering (240 rejections). The post removes the NPC from the loop:
the guard is geometry under CTRL_GIRO_360 and the DLL only aims and fires.
"""
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT/'scripts/vendor')]
import nif_nodos
from parser_esm import Plugin
import build_plugin as B
import patch_plugin_v12 as P

CPP = (ROOT/'native/src/GuardRuntime.cpp').read_text(encoding='utf-8')
NIF = ROOT/'mod/meshes/AstraAsedio/ballesta_guardia.nif'


def pyn_available():
    import build_operador_malla as b
    return (Path(b.ADDON) / 'pyn').is_dir()


def body(signature):
    start = CPP.index(signature)
    depth, i = 0, CPP.index('{', start)
    first = i
    while True:
        depth += CPP[i] == '{'
        depth -= CPP[i] == '}'
        i += 1
        if depth == 0:
            return CPP[start:i]


class OperatorInModel(unittest.TestCase):
    def setUp(self):
        self.nif = nif_nodos.leer(str(NIF))
        self.by_name = {n['nombre']: (k, n) for k, n in self.nif['nodos'].items()}

    def test_operator_node_hangs_from_the_yaw_node(self):
        yaw_id, yaw = self.by_name['CTRL_GIRO_360']
        op_id, op = self.by_name['OPERADOR_SOPORTE']
        self.assertIn(op_id, yaw['hijos'])
        # v32: the node is the basket. At rest it is the identity; the DLL only writes the z of its translation
        # (hangBasket). Shapes are authored in the yaw frame. No rotation, no scale, ever.
        self.assertEqual(op['tr'], (0.0, 0.0, 0.0))
        self.assertEqual(op['esc'], 1.0)
        self.assertEqual(op['rot'], (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0))

    @unittest.skipUnless(pyn_available(), 'PyNifly add-on not installed on this machine')
    def test_the_basket_clears_the_gun_over_the_whole_pitch_range(self):
        """v32: the basket rides up and down with the cradle's tail. Over the DLL's whole pitch range, measured on the
        shipped NIF: nothing of the basket or its chains touches the cradle, the guide posts, the turntable, the deck
        or the pedestal base, and the guard stands clear of the tub's wall (scripts/verify_canasta_v32.py)."""
        import verify_canasta_v32 as V
        r = V.check()
        self.assertEqual(r['pitch_range'], (-42.0, 15.0))
        self.assertEqual(r['failures'], {}, r['worst'])
        self.assertGreaterEqual(r['worst']['basket-cradle'][0], 5.0)       # 7 u at the closest pose
        self.assertGreaterEqual(r['worst']['basket-deck'][0], 9.0)         # floor 10 u over the deck at +15

    @unittest.skipUnless(pyn_available(), 'PyNifly add-on not installed on this machine')
    def test_the_basket_check_can_fail_one_degree_past_the_limit(self):
        """+15 is the limit because at +16 the basket's floor comes within 1.5 u of its guide posts' base."""
        import verify_canasta_v32 as V
        r = V.check(pitch_range=(16.0, 16.0), yaw_step=30)
        self.assertIn('basket-guide', r['failures'])

    def test_contract_nodes_survive(self):
        # The DLL and the Papyrus contract resolve these by name; v22 lost some of them on a Blender round trip.
        for name in ('ProjectileNode', 'AstraSightCameraNode', 'OperatorNode', 'CTRL_ELEVACION', 'VIROTE_VISUAL',
                     'CTRL_BRAZO_D', 'CTRL_BRAZO_I', 'AstraSightFrontPost'):
            self.assertIn(name, self.by_name, name)
        types = [t for t, _, _ in self.nif['bloques']]
        self.assertEqual(types.count('NiControllerSequence'), 2)      # Fire + Reset
        self.assertIn('bhkCompressedMeshShape', types)
        self.assertIn('NiControllerManager', types)

    def test_guard_and_support_geometry_present(self):
        strings = ' '.join(self.nif['strings']) if isinstance(self.nif['strings'], list) else str(self.nif['strings'])
        for name in ('Guardia_StormCloak', 'Guardia_Helmet', 'Guardia_Boots', 'Guardia_HandMaleBig3rd', 'Guardia_MaleHeadIMF',
                     'Canasta_duelas', 'Canasta_bastidor', 'Canasta_herrajes', 'CadenaForma_I', 'CadenaForma_D',
                     'Colgadero_herraje', 'Guia_postes', 'Guia_zunchos'):
            self.assertIn(name, strings, name)


class PostDriver(unittest.TestCase):
    def test_posts_run_every_frame_and_before_the_lease_slots(self):
        tick = body('void GuardRuntime::tick(float dt)')
        self.assertIn('tickPosts(', tick)
        self.assertLess(tick.index('tickPosts('), tick.index('for(auto& s:slots_)'))

    def test_legacy_lease_never_takes_a_gun_with_its_own_operator(self):
        begin = body('bool GuardRuntime::begin(')
        self.assertIn('OPERADOR_SOPORTE', begin)

    def test_post_needs_no_oar_nor_operator_actor(self):
        posts = body('void GuardRuntime::tickPosts(')
        for forbidden in ('requestClip(', 'playHold(', 'operatorFailure(', 'operatorPackage(', 'oar_', 'handErrors('):
            self.assertNotIn(forbidden, posts, forbidden)

    def test_actor_scan_cap_is_not_the_old_512(self):
        # visited>512 silently emptied the target list in a city (visited=2109 in the 2026-10-12 log).
        self.assertNotRegex(CPP, r'\+\+visited>512')
        # playerHunted, targets, shoot (+ the reference-guard search in targets, which counts with `seen`)
        # + v33.6 watchDragons (the once-a-second dragon log)
        self.assertEqual(len(re.findall(r'\+\+(?:visited|seen)>GuardActorScanCap', CPP)), 5)

    def test_shot_credit_and_failures_do_not_touch_a_lease_that_a_post_lacks(self):
        shoot = body('bool GuardRuntime::shoot(')
        self.assertIn('guard?guard:RE::TESForm::LookupByID<RE::Actor>(s.reference)', shoot)
        for call in ('cancel(s,true,"engine launch returned no projectile")', 'cancel(s,true,"projectile speed scalar unknown")'):
            self.assertRegex(shoot, r'if\(guard\)' + re.escape(call))

    def test_forms_the_post_resolves_match_the_placed_references(self):
        """weapon/ammo/sound ids hard-coded for the post == what the REFR VMAD of both guns carries."""
        acquire = body('bool GuardRuntime::postAcquire(')
        ids = dict(zip(('weapon', 'ammo', 'sound'), (int(x, 16) for x in re.findall(r'LookupForm<[^>]+>\((0x[0-9A-Fa-f]+),"DragonsreachBallistae\.esp"\)', acquire))))
        self.assertEqual(set(ids), {'weapon', 'ammo', 'sound'})
        plugin = Plugin(ROOT/'addons/WhiterunTorres/DragonsreachBallistae_WhiterunTowers.esp')
        records = P.record_map(plugin)
        for gun in (0xB70, 0xB80):
            raw = records[0x04000000 + gun]
            vm = B.read_vmad(dict(Plugin.subrecords(raw[24:]))['VMAD'])
            script = next(s for s in vm['scripts'] if s['name'] == 'AstraAsedioGuard')
            for prop, key in (('Launcher', 'weapon'), ('ShotAmmo', 'ammo'), ('ShotSound', 'sound')):
                form = script['properties'][prop]['value']['form_id']
                self.assertEqual(form & 0xFFFFFF, ids[key], f'{gun:#x} {prop}')
                self.assertEqual(form >> 24, 3, 'master index 03 = AstraAsedio.esp')

    def test_post_station_ids_match_the_station_pairs(self):
        """v33: the posts come from the GuardPosts table; the two tower pairs are the v31 ones, in the same order."""
        policy = (ROOT/'native/include/Astra/GuardPolicy.h').read_text(encoding='utf-8')
        rows = re.findall(r'\{(0x[0-9A-Fa-f]+),(0x[0-9A-Fa-f]+|0),GuardPostKind::(city|camp),\w+\}', policy)
        self.assertEqual(len(rows), 6)
        self.assertEqual([(int(g, 16), int(n, 16)) for g, n, _ in rows[:2]], [(0xB70, 0xB71), (0xB80, 0xB81)])
        self.assertEqual([k for _, _, k in rows], ['city', 'city', 'city', 'camp', 'camp', 'camp'])
        self.assertEqual(len({int(g, 16) for g, _, _ in rows}), 6)               # no gun listed twice
        self.assertIn('inline constexpr size_t GuardMaxPosts=6;', policy)
        tick = body('void GuardRuntime::tickPosts(')
        # v33.14: the ids still come from the table, resolved once (LookupForm(id, plugin) walks every plugin file)
        self.assertIn('resolvedPosts()[i]', tick)
        self.assertNotIn('LookupForm<RE::TESObjectREFR>(GuardPosts', tick)
        resolve = body('const std::array<PostIds,GuardMaxPosts>& resolvedPosts(')
        self.assertIn('GuardPosts[i].gun', resolve)
        self.assertIn('GuardPosts[i].npc', resolve)
        self.assertIn('static const auto ids=', resolve)
        self.assertNotIn('0xB70', tick)
        self.assertEqual(len(re.findall(r'posts_\{\}', (ROOT/'native/include/Astra/GuardRuntime.h').read_text())), 1)

    def test_camp_and_city_sides(self):
        """v33: a camp shoots the player on sight and its friends are bandits; a city keeps the `hunted` rule (no house
        exemption: GLOB HPWhiterun is the house price, 5000, and silenced every city post in the 2026-10-16 test)."""
        enemy = body('bool enemy(')
        self.assertIn('GuardAllowPlayerTarget&&(camp||(hunted&&a->IsInCombat()))', enemy)
        targets = body('void GuardRuntime::targets(')
        self.assertIn('0x1BCC0', targets)                                              # BanditFaction
        self.assertIn('bool hunted=s.camp||playerHunted(guard);', targets)
        shoot = body('bool GuardRuntime::shoot(')
        self.assertIn('bool hunted=targetIsPlayer&&(s.camp||playerHunted(guard));', shoot)
        self.assertEqual(len(re.findall(r'enemy\(target,\w+(?:\.get\(\))?,(?:hunted|s\.hunted),s\.camp\)', CPP)), 4)
        self.assertNotIn('homeOwned', CPP)
        self.assertNotIn('0xF728B', (ROOT/'native/include/Astra/GuardPolicy.h').read_text(encoding='utf-8'))

class PostShooting(unittest.TestCase):
    """v31.2: what the 2026-10-12 17:5x log showed (bounces on B80, every shot refused on B70/B80)."""

    def test_bystander_without_measurable_bounds_does_not_veto_the_shot(self):
        shoot = body('bool GuardRuntime::shoot(')
        loop = shoot[shoot.index('process->ForAllActors'):shoot.index('if(!alive(player))')]
        self.assertIn('GuardProtected{where,60.,170.}', loop)          # conservative capsule instead of a veto
        self.assertNotRegex(loop, r'if\(!bounds\)\{unknown=true')
        self.assertIn('length(where-muzzle)>6500', loop)               # only what the bolt can reach
        self.assertIn('acell->GetbhkWorld()!=world', loop)             # only the same physics world

    def test_refusals_say_what_was_hit(self):
        shoot = body('bool GuardRuntime::shoot(')
        for needle in ('s.shotDetail=fmt::format("ray known=', 's.shotDetail=fmt::format("segment {}/{}',
                       's.shotDetail=fmt::format("|bore-solved|=', 's.shotDetail=fmt::format("actor {:08X}'):
            self.assertIn(needle, shoot, needle)
        posts = body('void GuardRuntime::tickPosts(')
        self.assertIn('detail={}', posts)

    def test_post_candidates_are_judged_from_the_muzzle_they_would_have(self):
        targets = body('void GuardRuntime::targets(')
        self.assertIn('auto muzzleAt=[&](double yawDeg,double pitchDeg)', targets)
        self.assertIn('muzzleAt(yawDeg,std::clamp(pitchDeg,GuardPitchMin,GuardPitchMax))', targets)
        self.assertIn('std::abs(yawDeg)>GuardYawLimit', targets)
        # the live muzzle is only used by the legacy lease path
        self.assertIn('if(!havePost)return visible(a,viewer,from(muzzle->world.translate));', targets)
        # a failed ray does not drop the current target for 0.8 s
        self.assertIn('clock_-s.targetSeenAt<.8', targets)

    def test_muzzle_geometry_mirrors_postpose(self):
        """muzzleAt() must compose the nodes exactly as postPose() writes them: yaw then pitch about -X."""
        pose = body('bool GuardRuntime::postPose(')
        targets = body('void GuardRuntime::targets(')
        self.assertIn('rz(rad(yawValue))*s.yawBase', pose)
        self.assertIn('rx(-rad(pitchValue))*s.pitchBase', pose)
        self.assertIn('rz(rad(yawDeg))*(tPitch+rx(-rad(pitchDeg))*tMuzzle)', targets)


def chain_specs():
    """[(node, anchor in the gun root at rest, foot in the gun root at rest)] and the length, parsed from the DLL."""
    import build_operador_malla as b
    spec = re.search(r'const std::array<ChainSpec,2> chains\{\{(.*?)\}\};', CPP, re.S).group(1)
    rows = re.findall(r'\{"(CADENA_[ID])",\{([^}]*)\},\{([^}]*)\}\}', spec)

    def num(text, offset):
        x, y, z = (eval(part, {}, {}) for part in text.split(','))
        return (x, y, z + offset)
    length = eval(re.search(r'constexpr double ChainLength=([^;]+);', CPP).group(1), {}, {})
    return [(n, num(a, b.PITCH_PIVOT_Z), num(f, b.YAW_Z)) for n, a, f in rows], length


class HangingBasket(unittest.TestCase):
    """v32: the DLL hangs the basket every frame; its constants must be the ones the NIF was built with."""

    def test_chain_constants_match_the_builder(self):
        import build_operador_malla as b
        rows, length = chain_specs()
        self.assertEqual([r[0] for r in rows], ['CADENA_I', 'CADENA_D'])
        for (name, anchor, foot), sx in zip(rows, (1, -1)):
            for got, want in zip(anchor, (sx * b.CADENA_A[0], b.CADENA_A[1], b.CADENA_A[2])):
                self.assertAlmostEqual(got, want, places=9)
            for got, want in zip(foot, (sx * b.CADENA_B[0], b.CADENA_B[1], b.CADENA_B[2])):
                self.assertAlmostEqual(got, want, places=9)
        self.assertAlmostEqual(length, b.CADENA_L, places=9)

    def test_the_dll_formula_is_the_builders(self):
        """hangBasket, transcribed with the constants parsed from the DLL, gives colgado()'s rise at every pitch."""
        import math
        import numpy as np
        import build_operador_malla as b
        rows, length = chain_specs()
        name, anchor, foot = rows[0]
        policy = (ROOT/'native/include/Astra/GuardPolicy.h').read_text()
        lo = float(re.search(r'constexpr double GuardPitchMin=(-?[0-9.]+)', policy).group(1))
        hi = float(re.search(r'constexpr double GuardPitchMax=(-?[0-9.]+)', policy).group(1))
        self.assertEqual((lo, hi), (-42.0, 15.0))
        rises = []
        for pitch in np.arange(lo, hi + 0.01, 0.5):
            c, s = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
            a = np.array([[1, 0, 0], [0, c, s], [0, -s, c]]) @ np.array([anchor[0], anchor[1], anchor[2] - b.PITCH_PIVOT_Z])
            a = a + [0, 0, b.PITCH_PIVOT_Z - b.YAW_Z]                       # the pitch node's local translation
            dy = a[1] - foot[1]
            tz = a[2] - math.sqrt(length * length - dy * dy) - (foot[2] - b.YAW_Z)
            self.assertAlmostEqual(tz, b.colgado(pitch)[0], places=9)
            self.assertLess(abs(dy), length * math.sin(math.radians(30)), 'the chain would hang at more than 30 degrees')
            rises.append(tz)
        self.assertAlmostEqual(b.colgado(0)[0], 0.0, places=9)               # at rest the NIF is what the DLL writes
        self.assertAlmostEqual(max(rises), 107.6, delta=0.3)                 # up at -42
        self.assertAlmostEqual(min(rises), -32.6, delta=0.3)                 # down at +15

    def test_nif_has_both_chains_at_their_feet(self):
        import build_operador_malla as b
        by_name = {n['nombre']: n for n in nif_nodos.leer(str(NIF))['nodos'].values()}
        rows, _ = chain_specs()
        for name, anchor, foot in rows:
            got = by_name[name]['tr']
            for g, w in zip(got, (foot[0], foot[1], foot[2] - b.YAW_Z)):
                self.assertAlmostEqual(g, w, places=3)

    def test_basket_follows_the_pitch_every_frame(self):
        pose = body('bool GuardRuntime::postPose(')
        self.assertIn('hangBasket(root)', pose)
        self.assertLess(pose.index('transforms(yaw)'), pose.index('hangBasket(root)'))
        self.assertNotIn('aimLinks', CPP)
        hang = body('void hangBasket(')
        # an older NIF without chains keeps its support where it is; the basket never rotates
        self.assertIn('!root->GetObjectByName(chains[0].node))return;', hang)
        self.assertNotIn('basket->local.rotate=', hang)

    def test_mount_returns_to_centre_without_a_target(self):
        posts = body('void GuardRuntime::tickPosts(')
        self.assertRegex(posts, r'lastTargetAt>0&&clock_-s\.lastTargetAt>4\.\)desired=0')

    def test_chain_node_names_differ_from_their_shape_names(self):
        # Skyrim compares node names without case: a shape named like its parent node hides the node from
        # GetObjectByName (the DLL looks the node up).
        nif = nif_nodos.leer(str(NIF))
        strings = [s for s in (nif['strings'] if isinstance(nif['strings'], list) else [])]
        lowered = [s.lower() for s in strings]
        for side in 'ID':
            self.assertEqual(lowered.count(f'cadena_{side}'.lower()), 1)


class BoltLaunch(unittest.TestCase):
    """v32: the 2026-10-14 test ("los proyectiles ... como que rebotaban en el piso de la ballesta y cambiaban la
    direccion"). The bolt was launched with angleX = 0 and the engine's later initialisation flattened it."""

    def test_the_bolt_leaves_with_the_bores_pitch(self):
        shoot = body('bool GuardRuntime::shoot(')
        self.assertIn('RE::Projectile::ProjectileRot angles{float(-std::asin(std::clamp(bore.z,-1.,1.))),float(std::atan2(bore.x,bore.y))};', shoot)
        self.assertNotIn('ProjectileRot angles{0,', shoot)
        # the same convention as the player's shot, which is game-tested
        fast = (ROOT/'native/src/FastShotRuntime.cpp').read_text(encoding='utf-8')
        self.assertIn('RE::Projectile::ProjectileRot angles{float(-std::asin(std::clamp(forward.z,-1.,1.))),float(std::atan2(forward.x,forward.y))};', fast)

    def test_post_bolts_are_sampled_in_flight(self):
        shoot = body('bool GuardRuntime::shoot(')
        self.assertIn('if(!guard){s.flight=handle;', shoot)
        self.assertLess(shoot.index('RE::Projectile::Launch(&handle,launch)'), shoot.index('if(!guard){s.flight=handle;'))
        posts = body('void GuardRuntime::tickPosts(')
        self.assertIn('sampleFlight(s);', posts)
        sample = body('void GuardRuntime::sampleFlight(')
        self.assertIn('constexpr std::array<double,3> at{.05,.25,.5};', sample)
        self.assertIn('offArc=', sample)


class MountedPlayerAndVisitors(unittest.TestCase):
    """v33.4 (test 2026-10-16): Mirmulnir flew off while the player was on the watchtower ballista; the khajiit caravan at
    the Whiterun gate held the gate and tower posts on itself."""

    def test_posts_only_watch_the_player_when_calm(self):
        targets = body('void GuardRuntime::targets(')
        self.assertIn('selectGuardTarget(candidates,s.target,from(root->world.translate),from(root->world.rotate),eye,true,!s.post)', targets)
        policy = (ROOT/'native/src/GuardPolicy.cpp').read_text(encoding='utf-8')
        self.assertIn('if(!watchVisitors&&!a.player&&!enemy)continue;', policy)

    def test_attackers_of_the_mounted_player_are_retained_and_reasserted(self):
        fast = (ROOT/'native/src/FastShotRuntime.cpp').read_text(encoding='utf-8')
        self.assertIn('scanThreats();', fast)
        self.assertIn('mountedThreatCaptured(', fast)
        self.assertIn('mountedThreatKept(', fast)
        self.assertIn('0x35D59', fast)                                   # ActorTypeDragon
        plugin = (ROOT/'native/src/Plugin.cpp').read_text(encoding='utf-8')
        self.assertIn('vm->RegisterFunction("GetMountedAttacker","AstraSightNative",GetMountedAttacker,true);', plugin)
        native = (ROOT/'mod/scripts/source/AstraSightNative.psc').read_text(encoding='utf-8')
        self.assertIn('Actor Function GetMountedAttacker(ObjectReference gun, int token, int index) Global Native', native)
        acti = (ROOT/'mod/scripts/source/AstraAsedioActi.psc').read_text(encoding='utf-8')
        retain = acti[acti.index('Function RetainMountedCombat('):acti.index('Function EndSession()')]
        self.assertIn('RetainMountedAttackers(expectedGeneration, expectedToken)', retain)
        self.assertIn('attacker.StartCombat(wanted)', retain)                # the player, or the v33.12 ground decoy
        # v33.6: no v33.5 decoy behind the operator -- that invisible guard froze Mirmulnir in a hover (log 2026-10-16
        # 19:54). v33.12 brings a stand-in back only on the ground, placed natively by the landing table (no MoveTo)
        self.assertNotIn('MountedDecoy', acti)
        self.assertIn('AstraSightNative.PlaceLandingDecoy(Self)', acti)
        self.assertIn('AstraSightNative.GetMountedAttacker(Self, expectedToken, index)', retain)
        self.assertIn('nextCombatRetain = now + 0.5', acti)
        # the attacker walk no longer hides behind the player's own (usually None) combat target
        head = retain[:retain.index('Actor target = retainedCombatTarget')]
        self.assertNotIn('target == None', head)
        # v33.10: the v33.7 no-landing combat-style change is gone (Mirmulnir stayed airborne down to no health, 12:18);
        # the kept dragon only feeds the vanilla enemy health bar, dropped by the always-running guard pump
        self.assertIn('mountedAirborneKeep(a.get())', fast)
        self.assertNotIn('flightData', fast)
        self.assertIn('meter.Invoke("SetPercent"', fast)
        self.assertIn('installEnemyHealthBar();', (ROOT/'native/src/Plugin.cpp').read_text(encoding='utf-8'))
        self.assertIn('mountedAirborneTick();', body('void GuardRuntime::tick(float dt)'))
        # landing is steered in Papyrus: the user's open-ground point by the watchtower ballista, search flights off
        self.assertIn('SetForcedLandingMarker(marker)', acti)
        self.assertIn('SetAllowFlyingEx(true, true, false)', acti)
        # v33.14 review: the player is never told to start combat (the engine refuses it, two errors every 0.5 s);
        # the release gives back the quest's landing marker and only re-enables flight that nobody disabled since;
        # the decoy (a copy of a Whiterun guard near the line of fire) is a ghost with no crime faction.
        self.assertNotIn('operator.StartCombat(', acti)
        self.assertIn('landingPreviousMarker = dragon.GetForcedLandingMarker()', acti)
        self.assertIn('dragon.SetForcedLandingMarker(previous)', acti)
        self.assertNotIn('ClearForcedLandingMarker()', acti)
        self.assertIn('if dragon.IsAllowedToFly()', acti)
        self.assertIn('decoy.SetGhost(true)', acti)
        self.assertIn('decoy.SetCrimeFaction(None)', acti)
        end = acti[acti.index('Function EndSession()'):]
        self.assertIn('ReleaseLandingDragon()', end[:end.index('EndFunction')])
        # and the shipped bytecode carries the calls
        pas = (ROOT/'reports/papyrus_bytecode/AstraAsedioActi.disassemble.pas').read_text(encoding='utf-8-sig')
        self.assertIn('CallStatic astrasightnative GetMountedAttacker', pas)


if __name__ == '__main__':
    unittest.main()
