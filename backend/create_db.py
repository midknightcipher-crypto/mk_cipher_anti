import psycopg

conn = psycopg.connect('host=localhost user=postgres password=Manish123')
conn.autocommit = True
cur = conn.cursor()
cur.execute('SELECT 1 FROM pg_database WHERE datname = %s', ('midknight_cipher',))
exists = cur.fetchone()
print('Database exists:', exists)
if not exists:
    cur.execute('CREATE DATABASE midknight_cipher')
    print('Database created')
conn.close()
