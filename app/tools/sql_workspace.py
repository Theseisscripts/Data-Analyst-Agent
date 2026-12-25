"""Safe, read-only SQL analysis over in-memory dataset snapshots using DuckDB."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

import duckdb
import pandas as pd


class SQLWorkspaceError(ValueError):
    """A user-safe SQL validation or execution error."""


@dataclass(frozen=True, slots=True)
class SQLQueryResult:
    dataframe: pd.DataFrame
    columns: tuple[str, ...]
    row_count: int
    truncated: bool
    elapsed_ms: float


# Table functions and file/network access are not needed for dataset analysis.
_FORBIDDEN_TOKENS = re.compile(
    r"\b(ATTACH|DETACH|INSTALL|LOAD|COPY|EXPORT|IMPORT|PRAGMA|CALL|SET|RESET|"
    r"CREATE|ALTER|DROP|INSERT|UPDATE|DELETE|MERGE|TRUNCATE|VACUUM|CHECKPOINT|INTO|"
    r"READ_CSV|READ_CSV_AUTO|READ_PARQUET|READ_JSON|READ_JSON_AUTO|PARQUET_SCAN|"
    r"GLOB|HTTPFS|HTTP_GET|HTTP_POST|SHELL)\b",
    re.IGNORECASE,
)
_FORBIDDEN_FUNCTIONS = re.compile(
    r"\b(read_csv|read_csv_auto|read_parquet|read_json|read_json_auto|parquet_scan|"
    r"glob|sqlite_scan|postgres_scan|mysql_scan|iceberg_scan|delta_scan|"
    r"http_get|http_post|read_blob|write_blob|read_text|read_file|write_file|write_csv|write_parquet|query|query_table|query_table_function|nextval|setseed)\s*\(",
    re.IGNORECASE,
)


def validate_read_only_sql(sql: str) -> str:
    """Accept exactly one SELECT query (including SELECT-based CTEs)."""
    if not isinstance(sql, str) or not sql.strip():
        raise SQLWorkspaceError("Enter a SQL query before running it.")
    if len(sql) > 20_000:
        raise SQLWorkspaceError("The query is too long. Keep it under 20,000 characters.")

    try:
        statements = duckdb.extract_statements(sql)
    except Exception as exc:
        raise SQLWorkspaceError(f"SQL syntax error: {exc}") from exc
    if len(statements) != 1:
        raise SQLWorkspaceError("Only one SQL statement can be run at a time.")
    statement = statements[0]
    statement_type = str(statement.type).upper()
    if not statement_type.endswith("SELECT"):
        raise SQLWorkspaceError("Only read-only SELECT queries (including WITH ... SELECT) are allowed.")

    # DuckDB's parser classifies a WITH query by its final SELECT. Additional
    # token checks deny administrative statements and external data functions.
    without_comments = re.sub(r"--[^\n]*|/\*[\s\S]*?\*/", " ", sql)
    if _FORBIDDEN_TOKENS.search(without_comments) or _FORBIDDEN_FUNCTIONS.search(without_comments):
        raise SQLWorkspaceError("This query contains a blocked command or external-access function.")
    if "?" in without_comments or "$" in without_comments:
        raise SQLWorkspaceError("SQL parameters are not supported in this workspace.")
    return sql.strip().rstrip(";").strip()


def _quote_identifier(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _safe_view_name(dataset_id: str) -> str:
    suffix = re.sub(r"[^a-fA-F0-9]", "", dataset_id)[:16].lower()
    if not suffix:
        raise SQLWorkspaceError("A dataset has an invalid identifier.")
    return f"ds_{suffix}"


class SQLWorkspace:
    """An isolated DuckDB connection exposing only registered DataFrame views."""

    def __init__(self, datasets: Iterable[object], *, max_result_rows: int = 10_000) -> None:
        if max_result_rows < 1:
            raise ValueError("max_result_rows must be positive")
        self.max_result_rows = max_result_rows
        try:
            self.connection = duckdb.connect(
                database=":memory:",
                config={
                    "enable_external_access": "false",
                    "allow_unsigned_extensions": "false",
                    "autoinstall_known_extensions": "false",
                    "autoload_known_extensions": "false",
                    "threads": "2",
                },
            )
            self.connection.execute("SET memory_limit = '512MB'")
            self.connection.execute("SET max_expression_depth = 1000")
            self.dataset_views: dict[str, str] = {}
            for dataset in datasets:
                view_name = _safe_view_name(dataset.dataset_id)
                self.connection.register(f"_data_{view_name}", dataset.dataframe)
                self.connection.execute(
                    f"CREATE VIEW {_quote_identifier(view_name)} AS "
                    f"SELECT * FROM _data_{view_name}"
                )
                self.dataset_views[dataset.dataset_id] = view_name
        except Exception as exc:
            self.close()
            raise SQLWorkspaceError(f"Could not prepare datasets for SQL: {exc}") from exc

    def run(self, sql: str) -> SQLQueryResult:
        """Validate and execute a bounded read-only query."""
        query = validate_read_only_sql(sql)
        import time

        started = time.perf_counter()
        try:
            # The inner query remains user-authored SELECT SQL. LIMIT bounds
            # materialized output; external access is disabled on the connection.
            bounded = (
                f"SELECT * FROM ({query}) AS _sql_result "
                f"LIMIT {int(self.max_result_rows) + 1}"
            )
            result = self.connection.execute(bounded)
            dataframe = result.fetch_df()
        except Exception as exc:
            message = str(exc).split("\nLINE", 1)[0]
            raise SQLWorkspaceError(f"Query could not be executed: {message}") from exc

        truncated = len(dataframe) > self.max_result_rows
        if truncated:
            dataframe = dataframe.iloc[: self.max_result_rows].copy()
        elapsed_ms = (time.perf_counter() - started) * 1000
        return SQLQueryResult(
            dataframe=dataframe,
            columns=tuple(str(column) for column in dataframe.columns),
            row_count=len(dataframe),
            truncated=truncated,
            elapsed_ms=elapsed_ms,
        )

    def close(self) -> None:
        connection = getattr(self, "connection", None)
        if connection is not None:
            try:
                connection.close()
            except Exception:
                pass
            self.connection = None
