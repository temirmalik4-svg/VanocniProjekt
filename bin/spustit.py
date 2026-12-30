# Spusteni aplikace bez vyvojoveho prostredi.

import os
import sys

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(KOREN, "src"))

from aplikace import main

if __name__ == "__main__":
    main()
