#!/usr/bin/env python3
"""
Apply seed data to the database.
Run this from the backend directory with: python scripts/apply_seed.py
"""
import os
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

import psycopg
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    print("ERROR: DATABASE_URL environment variable not set.")
    print("Set it with: $env:DATABASE_URL = 'your_connection_string'")
    sys.exit(1)

# Path to seed.sql (in parent database directory)
seed_path = Path(__file__).parent.parent.parent / "database" / "seed.sql"

if not seed_path.exists():
    print(f"ERROR: Seed file not found at {seed_path}")
    sys.exit(1)

print(f"Connecting to database...")
print(f"Seed file: {seed_path}")

try:
    # Read the seed SQL file
    with open(seed_path, 'r', encoding='utf-8') as f:
        seed_sql = f.read()

    # Connect and execute
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            print("Executing seed data...")
            cur.execute(seed_sql)
            conn.commit()
            print("✓ Seed data applied successfully!")

except Exception as e:
    print(f"ERROR: Failed to apply seed data: {e}")
    sys.exit(1)
