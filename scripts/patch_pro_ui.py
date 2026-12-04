"""Hide Dai Music Player Pro purchase and settings entry points."""

from __future__ import annotations

import argparse
import re
from pathlib import Path


PRO_CARD_CALL = (
    "    invoke-static/range {v1 .. v18}, "
    "Landroidx/core/c84;->ԫ(Landroidx/core/rn;Ljava/lang/String;"
    "Landroidx/core/e61;ZLandroidx/core/ir1;Landroidx/core/ep1;"
    "Landroidx/core/ѡ;JLjava/lang/String;JLandroidx/core/vn;"
    "Landroidx/core/y60;Landroidx/core/ࡓ;III)V"
)
PRO_CARD_NOP = "    nop\n    nop\n    nop"
METHOD_RE = re.compile(
    r"(?ms)(^\.method[^\r\n]*\r?\n)"
    r"(\s*\.locals\s+\d+\s*\r?\n)"
    r".*?"
    r"(^\.end method\s*$)"
)


def _replace_methods(source: str) -> tuple[str, int]:
    def replace(match: re.Match[str]) -> str:
        return (
            f"{match.group(1)}{match.group(2)}\n"
            f"    return-void\n{match.group(3)}"
        )

    return METHOD_RE.subn(replace, source)


def _patch_navigation_file(path: Path) -> int:
    source = path.read_text(encoding="utf-8")
    patched, count = _replace_methods(source)
    if count != 2:
        raise RuntimeError(f"Expected 2 navigation methods in {path}, found {count}")
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(patched)
    return count


def _patch_card_renderer(path: Path) -> int:
    source = path.read_text(encoding="utf-8")
    call_count = source.count(PRO_CARD_CALL)
    if call_count == 0:
        nop_count = source.count(PRO_CARD_NOP)
        if nop_count < 2:
            raise RuntimeError(
                f"Expected two Pro card replacements in {path}, found {nop_count}"
            )
        return 0
    if call_count != 2:
        raise RuntimeError(f"Expected 2 Pro card render calls in {path}, found {call_count}")
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(source.replace(PRO_CARD_CALL, PRO_CARD_NOP))
    return call_count


def patch_decoded(decoded: Path) -> int:
    core = decoded / "smali" / "androidx" / "core"
    navigation_count = sum(
        _patch_navigation_file(core / name) for name in ("qk2.smali", "ia3.smali")
    )
    card_count = _patch_card_renderer(core / "b60.smali")
    print(
        f"Pro UI patch applied: {navigation_count} navigation method(s), "
        f"{card_count} card call(s)"
    )
    return navigation_count + card_count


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
