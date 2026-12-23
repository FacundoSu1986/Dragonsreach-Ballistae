"""1.0.1 activation fixes, on the released PSC in papyrus/ (not the v21 package in mod/).

These run the actual Papyrus branches with native boundary fixtures. They are not a Skyrim run:
the save/reload cases model only what a save keeps (script variables) and what it does not (the
clock of Utility.GetCurrentRealTime, which starts from zero with every game process).
"""
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from tests import test_camera_aim
from tests.test_native_sight import NativeSightFixture

ROOT = Path(__file__).resolve().parents[1]
RELEASE = ROOT / 'papyrus/AstraAsedioActi.psc'
RELEASE_SESSION = ROOT / 'papyrus/AstraAsedioSession.psc'
# NiControllerSequence names present in the published ballesta.nif.
BALLISTA_SEQUENCES = {'Fire', 'Reset'}


class Global:
    def __init__(self, value=0):
        self.value = value

    def GetValue(self):
        return self.value

    def SetValue(self, value):
        self.value = value


class ReleaseActivation(unittest.TestCase):
    def fixture(self, sneaking=False, now=100.):
        with patch.object(test_camera_aim, 'ACTI', RELEASE), patch.object(test_camera_aim, 'SOURCE', RELEASE_SESSION):
            f = NativeSightFixture()
        f.version = 0x03060030
        f.vm.now = now
        self.sneaking = sneaking
        f.vm.state['player'].IsSneaking = lambda: self.sneaking
        f.vm.state['AstraSightNative'].GetAPIVersion = lambda: 4
        f.vm.state['AstraSightNative'].BeginFastSight = lambda *args: True
        f.vm.state['AstraSightNative'].IsEffectsQuiescent = lambda *args: True
        f.busy = f.vm.state['OcupadaGuardia'] = Global()
        f.animations = []
        f.vm.native['PlayGamebryoAnimation'] = lambda name, *args: (f.animations.append(name), name in BALLISTA_SEQUENCES)[-1]
        return f

    def rejections(self, f):
        return [c for c in f.calls if c[0] == 'reject']

    def mounted(self, f):
        self.assertEqual(self.rejections(f), [])
        return f.vm.state['operating']

    def test_first_activation_mounts(self):
        f = self.fixture(); f.enter()
        self.assertTrue(self.mounted(f)); self.assertEqual(f.busy.value, 1)

    def test_sneaking_player_mounts(self):
        # 1.0.0 played a missing "GuardiaCiclo" sequence here and ignored the ballista for 24 s.
        f = self.fixture(sneaking=True); f.enter()
        self.assertTrue(self.mounted(f)); self.assertEqual(f.animations, [])

    def test_sneaking_player_can_leave_by_activating(self):
        f = self.fixture(); f.enter(); self.assertTrue(self.mounted(f))
        self.sneaking = True; f.vm.now += 5.; f.enter()
        self.assertFalse(f.vm.state['operating'])

    def test_same_press_cannot_remount_but_the_next_one_can(self):
        f = self.fixture(); f.enter(); f.vm.now += 5.; f.vm.run('EndSession')
        f.vm.now += .1; f.enter()
        self.assertFalse(f.vm.state['operating'])
        f.vm.now += .3; f.enter()
        self.assertTrue(self.mounted(f))

    def test_ballista_mounts_after_the_game_is_restarted(self):
        # Two hours into a session the player dismounts, saves and quits. In the next process the
        # clock is back near zero while every script variable comes from the save.
        f = self.fixture(now=7200.); f.enter(); f.vm.now += 5.; f.vm.run('EndSession')
        f.vm.now = 40.; f.enter()
        self.assertTrue(self.mounted(f))

    def test_walking_past_and_restarting_does_not_lock_the_ballista(self):
        # OnUnload ends the session even if nobody mounted, so leaving the area was enough.
        f = self.fixture(now=7200.); f.vm.run('OnUnload')
        f.vm.now = 40.; f.enter()
        self.assertTrue(self.mounted(f))

    def test_flag_left_by_the_old_demo_is_released(self):
        f = self.fixture(now=40.); f.busy.value = 1
        f.vm.run('OnUpdate')
        self.assertEqual(f.busy.value, 0)

    def test_dismount_always_releases_the_guard_flag(self):
        f = self.fixture(); f.enter(); self.assertEqual(f.busy.value, 1)
        f.vm.now += 5.; f.vm.run('EndSession')
        self.assertEqual(f.busy.value, 0)

    def test_controller_only_plays_sequences_the_mesh_has(self):
        played = set(re.findall(r'PlayGamebryoAnimation\("(\w+)"', RELEASE.read_text(encoding='utf-8')))
        self.assertTrue(played); self.assertLessEqual(played, BALLISTA_SEQUENCES)


if __name__ == '__main__':
    unittest.main()
