# tests/conftest.py
import sys
from pathlib import Path

# Put repo root on sys.path so tests can `import compressor`
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
