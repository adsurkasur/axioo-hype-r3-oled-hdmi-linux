#!/usr/bin/env python3
"""Generate the HDMI workaround from the tested Axioo factory VBT."""
import argparse
import hashlib
from pathlib import Path
from struct import unpack_from

ORIGINAL_SHA256 = "ba69a7ec6c1911267d89c063765cd682799c6dcafb05325577ed08425c4f6d40"
PATCHED_SHA256 = "ebfcf67cff0975b26679f48a589fdd2591cd5f4e6e1ce9a879762098955e0f88"
FILENAME = "axioo-hype-r3-oled-dn25crv305-i915-hdmi-native-ddc.vbt"


def patch(original: bytes) -> bytes:
    if hashlib.sha256(original).hexdigest() != ORIGINAL_SHA256:
        raise ValueError("Unsupported VBT. The input must match the tested factory dump.")
    data = bytearray(original)
    vbt_size = unpack_from("<H", data, 24)[0]
    bdb = unpack_from("<I", data, 28)[0]
    block = bdb + unpack_from("<H", data, bdb + 18)[0]
    while data[block] != 2:
        block += 3 + unpack_from("<H", data, block + 1)[0]

    size = unpack_from("<H", data, block + 1)[0]
    payload = block + 3
    child_size = data[payload + 4]
    children = range(payload + 5, payload + size, child_size)
    tc2, = [child for child in children if data[child + 16] == 0x0F]
    # Keep DisplayPort on TC2 and release its HDMI/DVI claim on DDC.
    data[tc2 + 2:tc2 + 4] = (0x68C6).to_bytes(2, "little")
    data[26] = (data[26] + sum(original[:vbt_size]) - sum(data[:vbt_size])) % 256
    if hashlib.sha256(data).hexdigest() != PATCHED_SHA256:
        raise ValueError("Unexpected output. No firmware file was written.")
    return bytes(data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="factory i915_vbt dump")
    parser.add_argument("-o", "--output", type=Path, default=Path(FILENAME))
    args = parser.parse_args()

    try:
        patched = patch(args.input.read_bytes())
        with args.output.open("xb") as output:
            output.write(patched)
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(f"Wrote {args.output} ({PATCHED_SHA256})")


if __name__ == "__main__":
    main()
