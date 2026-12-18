import duckdb


def test_duckdb_answers_a_simple_query():
    result = duckdb.sql("SELECT 40 + 2").fetchall()[0][0]
    assert result == 42