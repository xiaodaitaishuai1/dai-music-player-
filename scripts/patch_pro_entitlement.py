"""Force the local Pro entitlement state to remain enabled."""

from __future__ import annotations

import argparse
from pathlib import Path


TARGET_RELATIVE_PATH = Path("smali") / "androidx" / "core" / "\u0997.smali"
SETTER_SIGNATURE = ".method public final \u052f(ZLandroidx/core/\u063e;)Ljava/lang/Object;"


def _patch_initial_state(source: str) -> tuple[str, int]:
    marker = 'const-string v1, "salt_player_pro"'
    marker_index = source.find(marker)
    if marker_index < 0:
        return source, 0

    result_index = source.find("    move-result v0\n", marker_index)
    if result_index < 0:
        raise RuntimeError("Could not find initial Pro state result")
    result_end = result_index + len("    move-result v0\n")

    following = source[result_end:]
    if following.lstrip().startswith("const/4 v0, 0x1"):
        return source, 0

    insertion = "    const/4 v0, 0x1\n"
    return source[:result_end] + insertion + source[result_end:], 1


def _patch_setter(source: str) -> tuple[str, int]:
    method_index = source.find(SETTER_SIGNATURE)
    if method_index < 0:
        raise RuntimeError("Could not find Pro state setter method")

    locals_marker = "\n    .locals 4\n"
    locals_index = source.find(locals_marker, method_index)
    if locals_index < 0:
        raise RuntimeError("Could not find Pro setter locals declaration")
    insertion_index = locals_index + len(locals_marker)

    following = source[insertion_index:]
    if following.lstrip().startswith("const/4 p1, 0x1"):
        return source, 0

    insertion = "\n    const/4 p1, 0x1"
    return source[:insertion_index] + insertion + source[insertion_index:], 1


def patch_file(target: Path) -> int:
    source = target.read_text(encoding="utf-8")
    source, initial_count = _patch_initial_state(source)
    source, setter_count = _patch_setter(source)
    if initial_count == 0 and setter_count == 0:
        already_initial = "const/4 v0, 0x1" in source
        already_setter = "const/4 p1, 0x1" in source
        if not (already_initial and already_setter):
            raise RuntimeError(f"Could not find Pro entitlement patch targets in {target}")
    with target.open("w", encoding="utf-8", newline="") as handle:
        handle.write(source)
    return initial_count + setter_count


def patch_decoded(decoded: Path) -> int:
    target = decoded / TARGET_RELATIVE_PATH
    count = patch_file(target)
    print(f"Pro entitlement patch applied: {count} change(s)")
    return count


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("decoded", type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    patch_decoded(args.decoded)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
