"""Release checks for PR2 integration and the two v30 runtime regressions."""
import hashlib
import json
import struct
import sys
import unittest
import zipfile
from pathlib import Path
from tests import test_v29_guard_simple as V29
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))

class Guard30(V29.Guard29):
    def test_version_is_360_everywhere(self):
        """The inherited version contract now expects 3.6.3."""
        plugin=(ROOT/'native/src/Plugin.cpp').read_text()
        for value in ('v.PluginVersion({3,6,3,0})','info->version=0x03060030','AstraSight 3.6.3 API 4'):
            self.assertIn(value,plugin)
        self.assertIn('REL::Version{3,6,3,0}',V29.CPP)
        self.assertIn('project(AstraSight VERSION 3.6.3',(ROOT/'native/CMakeLists.txt').read_text())
        self.assertIn('0x03060030',(ROOT/'native/verify_binary.py').read_text())
        self.assertIn('50724912',(ROOT/'scripts/build_native.py').read_text())

    def test_scene_assets_are_identical_to_v27(self):
        """Only the ten PR2 EDIDs may differ from the delivered scene."""
        from verify_resources_v30 import verify_resources
        self.assertGreaterEqual(len(verify_resources()),30)

    def test_runtime_uses_physical_placement_and_world_clock(self):
        tick=V29.body('void GuardRuntime::tick(float dt)')
        self.assertIn('guardFrame(paused(),blocked(),dt)',tick)
        self.assertIn('s.nextShot,placed==Pose::ok)',tick)
        # An active-world menu finishes a cycle before suspending new actions.
        self.assertLess(tick.index('reload(s,gun.get())'),tick.index('if(!frame.actions)'))
        self.assertIn('if(!frame.actions){s.lease.leaveEffect();continue;}',tick)

    def test_rename_exception_rejects_unrelated_bytes(self):
        from verify_resources_v30 import verify_city
        city=(ROOT/'addons/WhiterunTorres/DragonsreachBallistae_WhiterunTowers.esp').read_bytes()
        with zipfile.ZipFile(ROOT/'dist/AstraAsedio_QA_v27_Unificado_MO2.zip') as z:
            old=z.read('AstraAsedio_WhiterunTorres.esp')
        verify_city(old,city)
        for index in (8,len(city)-1):
            corrupt=bytearray(city);corrupt[index]^=1
            with self.assertRaises(AssertionError):verify_city(old,bytes(corrupt))
        with self.assertRaises(AssertionError):verify_city(old,old)

if __name__=='__main__':unittest.main()
