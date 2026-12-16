import sys
from pathlib import Path

from PIL import Image

if len(sys.argv) != 2:
    raise SystemExit("Usage: python create_icon.py <output.ico>")

root = Path(__file__).resolve().parents[1]
source = root / "public" / "codeatlas-icon.png"
destination = Path(sys.argv[1])

with Image.open(source) as image:
    image.convert("RGBA").save(
        destination,
        format="ICO",
        sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
    )
