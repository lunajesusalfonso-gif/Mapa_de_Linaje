"""Pruebas de la extracción de tablas: el linaje solo es útil si no inventa dependencias."""
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from mapa_linaje import _extraer_con_parser, extraer_tablas_limpio  # noqa: E402
from sqlglot.errors import SqlglotError  # noqa: E402

PLACEHOLDER_HANA = """
WITH base AS (
    SELECT * FROM "_SYS_BIC"."ventas.demo/VISTA_VENTAS"(PLACEHOLDER."$$FECHA$$" => '20260101')
)
SELECT * FROM base -- FROM comentario
"""

CASOS = [
    ("tabla con esquema", "SELECT * FROM dwh.fact_ventas", {"FACT_VENTAS"}),
    ("varios joins", "SELECT * FROM dwh.a1 a LEFT JOIN dwh.b1 b ON a.id = b.id", {"A1", "B1"}),
    ("cte", "WITH base AS (SELECT * FROM dwh.ventas) SELECT * FROM base", {"VENTAS"}),
    ("cte encadenadas", "WITH a AS (SELECT * FROM dwh.x1), b AS (SELECT * FROM a) SELECT * FROM b", {"X1"}),
    ("cte con el nombre de su tabla", "WITH ventas AS (SELECT * FROM dwh.ventas) SELECT * FROM ventas", {"VENTAS"}),
    ("comentario de línea", "SELECT * FROM dwh.ventas -- antes: FROM dwh.vieja", {"VENTAS"}),
    ("comentario de bloque", "SELECT * /* FROM dwh.vieja */ FROM dwh.ventas", {"VENTAS"}),
    ("texto literal", "SELECT 'FROM dwh.falsa' AS nota FROM dwh.ventas", {"VENTAS"}),
    ("subconsulta", "SELECT * FROM (SELECT * FROM dwh.ventas) t", {"VENTAS"}),
    ("extract no es tabla", "SELECT EXTRACT(YEAR FROM fecha) FROM dwh.ventas", {"VENTAS"}),
    ("union all", "SELECT id FROM dwh.fisica UNION ALL SELECT id FROM dwh.digital", {"FISICA", "DIGITAL"}),
    ("ruta de paquete HANA", 'SELECT * FROM "_SYS_BIC"."ventas.demo/VISTA_VENTAS"', {"VISTA_VENTAS"}),
    ("tabla DUMMY", "SELECT CURRENT_DATE FROM DUMMY", set()),
    ("varias sentencias", "SELECT 1 FROM dwh.uno; SELECT 2 FROM dwh.dos;", {"UNO", "DOS"}),
    ("vacío", "", set()),
    ("respaldo: placeholder HANA", PLACEHOLDER_HANA, {"VISTA_VENTAS"}),
]


@pytest.mark.parametrize("sql,esperado", [c[1:] for c in CASOS], ids=[c[0] for c in CASOS])
def test_extraccion(sql, esperado):
    assert extraer_tablas_limpio(sql) == esperado


def test_respaldo_cuando_el_parser_no_reconoce_la_sintaxis():
    sql = "WITH base AS (SELECT * FROM dwh.ventas) SELECT * FROM base WHERE ((( -- FROM dwh.vieja"
    with pytest.raises(SqlglotError):
        _extraer_con_parser(sql)
    assert extraer_tablas_limpio(sql) == {"VENTAS"}


def test_scripts_de_la_demo():
    sql = (RAIZ / "sql_ejemplo" / "ventas_mensuales.sql").read_text(encoding="utf-8")
    assert extraer_tablas_limpio(sql) == {"FACT_VENTAS", "DIM_CALENDARIO", "METAS_COMERCIALES"}
