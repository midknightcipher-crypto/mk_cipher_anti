import psycopg

# Connect to postgres database (not the target database)
conn = psycopg.connect('host=localhost user=postgres password=Manish123 dbname=postgres')
conn.autocommit = True
cur = conn.cursor()

# Terminate connections to the target database
cur.execute("""
    SELECT pg_terminate_backend(pg_stat_activity.pid)
    FROM pg_stat_activity
    WHERE pg_stat_activity.datname = 'midknight_cipher'
    AND pid <> pg_backend_pid();
""")

# Drop the database
cur.execute('DROP DATABASE IF EXISTS midknight_cipher')
print('Database dropped')

# Recreate the database
cur.execute('CREATE DATABASE midknight_cipher')
print('Database created')

conn.close()
