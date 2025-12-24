"""Test database connection."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

import psycopg2

try:
    conn = psycopg2.connect(
        host="localhost",
        port=5432,
        user="postgres",
        password="postgres",
        database="ai_feature_generator"
    )
    print("✓ Connection successful!")
    conn.close()
except Exception as e:
    print(f"✗ Connection failed: {e}")
    sys.exit(1)
