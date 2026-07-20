#!/bin/sh
set -e

echo "Waiting for PostgreSQL..."
python -c "
import sys, time
from sqlalchemy import create_engine, text
url = '$DATABASE_URL_SYNC'
for i in range(30):
    try:
        eng = create_engine(url)
        with eng.connect() as c:
            c.execute(text('SELECT 1'))
        print('PostgreSQL is ready')
        sys.exit(0)
    except Exception as e:
        print(f'Waiting for PostgreSQL ({i+1}/30): {e}')
        time.sleep(1)
print('PostgreSQL not ready after 30s, continuing...')
sys.exit(0)
"

echo "Running Alembic migrations..."
alembic upgrade head

echo "Starting application..."
exec "$@"
