import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "extra_pa"))
from measure import main

if __name__ == "__main__":
    main(here, 8)
