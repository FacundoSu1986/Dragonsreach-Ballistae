"""v33: every shipped plugin is light (ESL-flagged .esp) under its Dragonsreach Ballistae name; no test hall, no NAVI."""
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'scripts' / 'vendor')]
import esl_flag_v33 as E  # noqa: E402
import plugin_names_v33 as N  # noqa: E402
from parser_esm import Plugin  # noqa: E402


class LightPlugins(unittest.TestCase):
    def test_every_shipped_plugin_is_light_and_obeys_the_light_rules(self):
        self.assertEqual(E.LIGHT, N.SHIPPED)
        self.assertEqual(E.FULL, ())
        for rel in N.SHIPPED:
            path = ROOT / rel
            with self.subTest(plugin=rel):
                self.assertTrue(path.is_file())
                self.assertTrue(E.flags(path) & E.ESL_FLAG, 'not ESL-flagged')
                self.assertEqual(E.problems(path), [])                       # ids 0x800-0xFFF, no new CELL/WRLD
                self.assertEqual(path.suffix, '.esp')
                self.assertTrue(path.name.startswith('DragonsreachBallistae'))

    def test_the_test_hall_and_the_navi_override_are_gone(self):
        """The QA hall (CELL 0x807 AstraAsedioTest) was the only cell; its NAVI override replaced the game-wide navmesh
        info map. Both are gone from the main plugin and nothing points at them."""
        p = Plugin(str(ROOT / N.MAIN))
        kinds = {t for t, o, s, d in p.recorrer()}
        self.assertNotIn('CELL', kinds)
        self.assertNotIn('NAVI', kinds)
        self.assertNotIn('NAVM', kinds)
        ids = {p.form_id(o) for t, o, s, d in p.recorrer() if t not in ('GRUP', 'TES4')}
        self.assertNotIn(0x03000807, ids)
        hedr = dict(Plugin.subrecords(p.datos(0)))['HEDR']
        self.assertEqual(struct.unpack_from('<I', hedr, 4)[0], sum(1 for t, *_ in p.recorrer() if t != 'TES4'))

    def test_the_check_mode_passes_and_the_posts_builder_writes_the_flag(self):
        self.assertTrue(E.main(check=True))
        builder = (ROOT / 'scripts/build_puestos_v33_esp.py').read_text(encoding='utf-8')
        self.assertIn("autor='FacundoSu1986', esl=True,", builder)

    def test_the_check_can_fail(self):
        """A plugin with an id beyond 0xFFF or a new cell is refused (synthetic record list)."""
        original = E.new_records
        try:
            E.new_records = lambda path: [('STAT', 0x1000), ('CELL', 0x900)]
            self.assertEqual(E.problems(Path('x.esp')), ['STAT 001000 outside 0x800-0xFFF', 'new CELL 000900'])
        finally:
            E.new_records = original


class Rename(unittest.TestCase):
    """v33: plugins are found BY NAME at runtime; an old name left anywhere resolves to nothing, silently."""

    OLD = ('AstraAsedio.esp', 'AstraAsedio_Atalaya.esp', 'AstraAsedio_WhiterunTorres.esp', 'AstraAsedio_GuardAnim.esp',
           'AstraAsedio_Puestos.esp')

    def runtime_files(self):
        yield from (ROOT / 'native/src').glob('*.cpp')
        yield from (ROOT / 'native/include/Astra').glob('*.h')
        yield from (ROOT / 'mod/scripts/source').glob('*.psc')
        yield from (ROOT / 'addons/GuardAnim/meshes').rglob('config.json')

    def test_no_runtime_source_names_an_old_plugin(self):
        for path in self.runtime_files():
            text = path.read_text(encoding='utf-8', errors='replace')
            for old in self.OLD:
                with self.subTest(file=path.name, name=old):
                    self.assertNotIn(old, text)

    def test_masters_and_seq_files_use_the_new_names(self):
        for rel in N.SHIPPED:
            p = Plugin(str(ROOT / rel))
            masters = [v.rstrip(b'\0').decode() for k, v in Plugin.subrecords(p.datos(0)) if k == 'MAST']
            with self.subTest(plugin=rel):
                self.assertFalse(set(masters) & set(self.OLD), masters)
        for old, new in N.SEQ.items():
            self.assertFalse((ROOT / old).exists())
            self.assertTrue((ROOT / new).is_file())
            plugin = Path(new).stem + '.esp'
            self.assertIn(plugin, N.RENAMED.values())

    def test_the_dll_looks_up_every_plugin_it_needs_by_its_new_name(self):
        code = ''.join(p.read_text(encoding='utf-8') for p in [ROOT / 'native/src/GuardRuntime.cpp', ROOT / 'native/src/Plugin.cpp',
                                                           ROOT / 'native/include/Astra/GuardPolicy.h'])
        for name in ('DragonsreachBallistae.esp', 'DragonsreachBallistae_WhiterunTowers.esp',
                     'DragonsreachBallistae_GuardAnims.esp', 'DragonsreachBallistae_Outposts.esp'):
            self.assertIn('"' + name + '"', code)


if __name__ == '__main__':
    unittest.main()
