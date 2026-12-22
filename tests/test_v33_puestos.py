"""v33: platforms of the extra posts (bandit-camp lookout, Whiterun gate cap) and the N-post table."""
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT/'scripts/vendor')]
import platforms_v33_geometry as G3
import verify_firing_envelope_v31 as E
CFG = json.loads((ROOT/'config.json').read_text())


def pyn_available():
    import build_operador_malla as b
    return (Path(b.ADDON)/'pyn').is_dir()


class Geometry(unittest.TestCase):
    def test_both_sites_build_with_collision_inside_the_sector_envelope(self):
        for name in G3.SITES:
            site, parts, solids, decor, stats = G3.build(name, CFG)
            self.assertEqual(site['gun_local_pos'], [0.0, 0.0, site['deck_local_z']])
            self.assertTrue(20 <= len(solids) <= 80, (name, len(solids)))
            self.assertLess(stats['max'][0], 320)
            self.assertGreater(stats['min'][0], -320)

    def test_the_barrel_and_the_bolt_are_free_over_the_whole_sector(self):
        for name in G3.SITES:
            r = E.check(name, CFG, build=G3.build)
            self.assertEqual(r['blocked'], 0, '%s: %s' % (name, r['blocked_poses'][:3]))

    @unittest.skipUnless(pyn_available(), 'PyNifly add-on not installed on this machine')
    def test_the_turning_assembly_clears_both_platforms(self):
        import verify_gun_sweep_v31 as S
        for name in G3.SITES:
            r = S.check(name, CFG, yaw_step=10, pitch_step=6, turn_clearance=5.0, build=G3.build)
            self.assertEqual(r['conflicts'], [], '%s: %s' % (name, r['conflicts'][:3]))
            self.assertLess(r['max_radius'], 214.0)

    def test_the_check_can_fail(self):
        site, parts, solids, decor, stats = G3.build('campo', CFG)
        wall = {'t': 'box', 'lo': (-80, -170, 200), 'hi': (80, -160, 400)}
        r = E.check('campo', CFG, yaw_step=30, pitch_step=30, solids=solids + [wall], build=G3.build)
        self.assertGreater(r['blocked'], 0)


class PostTable(unittest.TestCase):
    def test_the_three_camps_and_the_gate_are_listed(self):
        policy = (ROOT/'native/include/Astra/GuardPolicy.h').read_text(encoding='utf-8')
        rows = re.findall(r'\{(0x[0-9A-Fa-f]+),(0x[0-9A-Fa-f]+|0),GuardPostKind::(city|camp),\w+\}', policy)
        self.assertEqual([k for _, _, k in rows][2:], ['city', 'camp', 'camp', 'camp'])
        self.assertEqual([int(g, 16) for g, _, _ in rows][2:], [0xBA0, 0xBB0, 0xBC0, 0xBD0])

    def test_a_camp_only_counts_its_own_bandits(self):
        """v33.14 review: a camp post credits its shot to a bandit and judges hostility against it. It must be one at the
        camp: with the nearest loaded bandit anywhere, a cleared camp kept shooting the player."""
        policy = (ROOT/'native/include/Astra/GuardPolicy.h').read_text(encoding='utf-8')
        radius = float(re.search(r'GuardCampReferenceRadius=([0-9.]+);', policy).group(1))
        self.assertGreaterEqual(radius, 3000.)
        self.assertLessEqual(radius, 6200.)                      # never beyond the post's own targeting range
        runtime = (ROOT/'native/src/GuardRuntime.cpp').read_text(encoding='utf-8')
        usable = re.search(r'auto usable=\[&\]\(RE::Actor\* a\)\{return ([^;]+);\};', runtime).group(1)
        self.assertIn('atCamp(a)', usable)   # 'near' is a windows.h macro (AE 1.7 build)
        self.assertIn('return !s.camp||length(from(a->GetPosition())-from(root->world.translate))<=GuardCampReferenceRadius;', runtime)

    def test_a_post_yields_its_gun_to_the_player(self):
        """v33.14 review: the Whiterun towers B70/B80 carry AstraAsedioStation, so the player can take them over while the
        DLL drives them as posts. The post must stand aside (no pose, no shot) while the player owns the gun."""
        runtime = (ROOT/'native/src/GuardRuntime.cpp').read_text(encoding='utf-8')
        tick = runtime[runtime.index('void GuardRuntime::tickPosts('):runtime.index('void GuardRuntime::tick(float dt)')]
        guard = tick.index('if(playerOwns_&&playerOwns_(gun->CreateRefHandle().native_handle()))')
        self.assertLess(guard, tick.index('postAcquire(s,gun,i)'))
        self.assertLess(guard, tick.index('targets(s,gun,nullptr)'))
        self.assertLess(guard, tick.index('shoot(s,gun,nullptr)'))


if __name__ == '__main__':
    unittest.main()


class PuestosPlugin(unittest.TestCase):
    """AstraAsedio_Puestos.esp: separate plugin, own records only, persistent references in Tamriel's persistent cell."""
    ESP = ROOT/'addons/Puestos/DragonsreachBallistae_Outposts.esp'

    def test_plugin_structure_and_references(self):
        import struct
        from parser_esm import Plugin
        p = Plugin(str(self.ESP))
        masters = [v.rstrip(b'\0') for k, v in Plugin.subrecords(p.datos(0)) if k == 'MAST']
        self.assertEqual(masters, [b'Skyrim.esm'])
        refs = {}
        for t, off, tam, pr in p.recorrer():
            if t == 'REFR':
                s = dict(Plugin.subrecords(p.datos(off)))
                refs[p.form_id(off)] = (struct.unpack('<I', s['NAME'])[0], struct.unpack('<6f', s['DATA']))
        guns = {0x1000BA0: 0x1000802, 0x1000BB0: 0x1000803, 0x1000BC0: 0x1000803, 0x1000BD0: 0x1000803}
        for gun, base in guns.items():
            self.assertEqual(refs[gun][0], base)                      # gate: guard operator; camps: bandit operator
            plat = refs[gun + 1]
            self.assertEqual(plat[1][:2], refs[gun][1][:2])           # platform and gun share the axis
            self.assertAlmostEqual(plat[1][5], refs[gun][1][5])       # and the heading
        self.assertEqual(len(refs), 8)

    def test_ids_match_the_policy_table_and_models_exist(self):
        policy = (ROOT/'native/include/Astra/GuardPolicy.h').read_text(encoding='utf-8')
        self.assertIn('GuardPuestosPlugin="DragonsreachBallistae_Outposts.esp"', policy)
        for n in ('puesto_campo', 'puesto_puerta', 'ballesta_bandido'):
            self.assertTrue((ROOT/'addons/Puestos/meshes/AstraAsedio'/(n + '.nif')).is_file(), n)
