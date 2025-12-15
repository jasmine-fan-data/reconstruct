import sys
from pathlib import Path

base = Path(__file__).parent / "vendor" / "site-packages"
if base.exists():
    sys.path.insert(0, str(base))
