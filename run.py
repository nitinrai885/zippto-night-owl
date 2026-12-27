import duckdb, re
con = duckdb.connect()
con.execute(open('sql/01_clean.sql').read())
parts = re.split(r'(?m)^-- (Q\d+)\n', open('sql/02_questions.sql').read())[1:]
for name, sql in zip(parts[::2], parts[1::2]):
    print(name); print(con.sql(sql).df().to_string(index=False))
con.execute("COPY orders TO 'data/orders_clean.parquet' (FORMAT parquet, COMPRESSION zstd)")
con.execute("COPY store_nights TO 'data/store_nights.parquet' (FORMAT parquet)")
