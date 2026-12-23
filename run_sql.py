import duckdb

detect_sql = open("sql/detect.sql", encoding="utf-8").read()
duckdb.sql(detect_sql).write_csv("output/my_breaks.csv")

enrich_sql = open("sql/enrich.sql", encoding="utf-8").read()
duckdb.sql(enrich_sql).write_csv("output/breaks_enriched.csv")