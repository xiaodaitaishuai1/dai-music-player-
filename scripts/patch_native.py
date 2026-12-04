"""Patch the native signature hash to match the local signing certificate."""

from __future__ import annotations

import argparse
import base64
import hashlib
import struct
import subprocess
from pathlib import Path


ORIGINAL_BYTES = bytes.fromhex("60 1a 8e 52 00 49 b7 72")
SIGNATURE_HASH_OFFSET = 0x1704


def mov_w_imm(imm16: int) -> bytes:
    """Encode MOVZ W0, #imm16."""
    return struct.pack("<I", 0x52800000 | ((imm16 & 0xFFFF) << 5))


def movk_w_imm_lsl16(imm16: int) -> bytes:
    """Encode MOVK W0, #imm16, LSL #16."""
    return struct.pack("<I", 0x72800000 | (1 << 21) | ((imm16 & 0xFFFF) << 5))


def cert_hash_code(cert_der: bytes) -> int:
    """Match java.security.Signature.hashCode() for a DER certificate."""
    value = 1
    for byte in cert_der:
        signed_byte = byte if byte < 128 else byte - 256
        value = (31 * value + signed_byte) & 0xFFFFFFFF
    return value - 0x100000000 if value >= 0x80000000 else value


def read_der(cert_pem: Path) -> bytes:
    result = subprocess.run(
        ["keytool", "-printcert", "-rfc", "-file", str(cert_pem)],
        capture_output=True,
        text=True,
        check=True,
    )
    body = "".join(
        line for line in result.stdout.splitlines() if "-----" not in line
    )
    return base64.b64decode(body)


def patch_native(so_path: Path, cert_pem: Path) -> int:
    new_hash = cert_hash_code(read_der(cert_pem))
    new_bytes = mov_w_imm(new_hash & 0xFFFF) + movk_w_imm_lsl16(
        (new_hash >> 16) & 0xFFFF
    )

    data = bytearray(so_path.read_bytes())
    current = bytes(data[SIGNATURE_HASH_OFFSET : SIGNATURE_HASH_OFFSET + 8])
    if current == ORIGINAL_BYTES:
        data[SIGNATURE_HASH_OFFSET : SIGNATURE_HASH_OFFSET + 8] = new_bytes
        so_path.write_bytes(bytes(data))
        print(f"Patched {so_path}: 0xBA4870D3 -> 0x{new_hash & 0xFFFFFFFF:08X}")
    elif current == new_bytes:
        print(f"Native signature hash already patched: 0x{new_hash & 0xFFFFFFFF:08X}")
    else:
        raise RuntimeError(
            f"Unexpected bytes at 0x{SIGNATURE_HASH_OFFSET:X}: {current.hex(' ')}"
        )

    print(f"sha256={hashlib.sha256(bytes(data)).hexdigest()}")
    return new_hash


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("so_path", type=Path)
    parser.add_argument("cert_pem", type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    patch_native(args.so_path, args.cert_pem)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
