#!/usr/bin/env python
"""Run database migrations manually."""

import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent))

from core.database import init_db

if __name__ == "__main__":
    print("Running database migrations...")
    init_db()
    print("✓ Database migrations completed successfully!")
