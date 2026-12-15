"""Offline differential tests against the unchanged Python text helpers."""
import pathlib
import random
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from local_radar import text

if len(sys.argv) != 2:
    raise SystemExit("Usage: python rust/tests/parity.py PATH_TO_RUST_BINARY")

binary = pathlib.Path(sys.argv[1]).resolve()
samples = [
    "", "İSTANBUL", "IĞDIR", "Şampiyon Kokoreç - Şube (1)",
    "Kalıcı olarak kapalı", "PERMANENTLY CLOSED", "Geçici olarak kapalı",
    "  Gaziantep\tOSB  ", "Kâğıt, Çiğ Köfte", "İzmir | Şube",
    "Mekân (Merkez)", "Çeşme", "😀 Şişli", "  ", "123",
]
rng = random.Random(20261216)
alphabet = "abc ABCçÇğĞıIİiöÖşŞüÜâîû0123-(),|\t"
samples.extend("".join(rng.choice(alphabet) for _ in range(rng.randrange(80))) for _ in range(100))
operations = {
    "fold": text.fold,
    "title": text.tr_title,
    "closed": lambda s: str(text.kapali_mi(s)).lower(),
    "popular-key": text._populer_anahtar,
}
count = 0
for operation, reference in operations.items():
    for sample in samples:
        output = subprocess.check_output([str(binary), operation, sample], encoding="utf-8")
        actual = output.removesuffix("\n")
        expected = reference(sample)
        if actual != expected:
            raise AssertionError((operation, sample, expected, actual))
        count += 1
print(f"{count} Python/Rust parity cases passed")
