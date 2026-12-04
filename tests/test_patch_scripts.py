import importlib.util
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_script(name):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PatchNativeTests(unittest.TestCase):
    def test_mov_and_movk_encode_expected_instructions(self):
        module = load_script("patch_native")
        self.assertEqual(module.mov_w_imm(0xD9A2).hex(), "40349b52")
        self.assertEqual(module.movk_w_imm_lsl16(0x8A4C).hex(), "8049b172")

    def test_cert_hash_code_matches_java_signed_int_hash(self):
        module = load_script("patch_native")
        self.assertEqual(module.cert_hash_code(bytes([0x01, 0x02])), 994)


class PatchProEntitlementTests(unittest.TestCase):
    def test_patches_initial_state_and_setter(self):
        module = load_script("patch_pro_entitlement")
        smali = (
            "    const-string v1, \"salt_player_pro\"\n"
            "    move-result v0\n"
            ".method public final \u052f(ZLandroidx/core/\u063e;)Ljava/lang/Object;\n"
            "    .locals 4\n"
            "    instance-of v0, p2, Landroidx/core/\u04fb;\n"
            ".end method\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            decoded = Path(tmp)
            target = decoded / "smali" / "androidx" / "core" / "\u0997.smali"
            target.parent.mkdir(parents=True)
            target.write_text(smali, encoding="utf-8")
            module.patch_file(target)
            patched = target.read_text(encoding="utf-8")
            self.assertEqual(patched.count("const/4 v0, 0x1"), 1)
            self.assertEqual(patched.count("const/4 p1, 0x1"), 1)

    def test_is_idempotent(self):
        module = load_script("patch_pro_entitlement")
        smali = (
            "    const-string v1, \"salt_player_pro\"\n"
            "    move-result v0\n"
            ".method public final \u052f(ZLandroidx/core/\u063e;)Ljava/lang/Object;\n"
            "    .locals 4\n"
            "    instance-of v0, p2, Landroidx/core/\u04fb;\n"
            ".end method\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "\u0997.smali"
            target.write_text(smali, encoding="utf-8")
            module.patch_file(target)
            module.patch_file(target)
            self.assertEqual(target.read_text(encoding="utf-8").count("const/4 p1, 0x1"), 1)


class PatchProUiTests(unittest.TestCase):
    def test_patches_two_navigation_methods_and_two_card_calls(self):
        module = load_script("patch_pro_ui")
        qk2 = ".method public static final a()V\n    .locals 1\n    return-void\n.end method\n.method public static final b()V\n    .locals 1\n    return-void\n.end method\n"
        ia3 = qk2
        b60 = (module.PRO_CARD_CALL + "\n") * 2
        with tempfile.TemporaryDirectory() as tmp:
            decoded = Path(tmp)
            core = decoded / "smali" / "androidx" / "core"
            core.mkdir(parents=True)
            (core / "qk2.smali").write_text(qk2, encoding="utf-8")
            (core / "ia3.smali").write_text(ia3, encoding="utf-8")
            (core / "b60.smali").write_text(b60, encoding="utf-8")
            module.patch_decoded(decoded)
            self.assertIn("return-void", (core / "qk2.smali").read_text(encoding="utf-8"))
            self.assertEqual((core / "b60.smali").read_text(encoding="utf-8").count("    nop\n    nop\n    nop"), 2)
            module.patch_decoded(decoded)


if __name__ == "__main__":
    unittest.main()
