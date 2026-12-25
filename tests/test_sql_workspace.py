"""Security and behavior tests for the read-only SQL workspace."""

from __future__ import annotations

import pandas as pd
import pytest

from app.models.dataset import Dataset
from app.services.dataset_registry import DatasetRegistry
from app.tools.sql_workspace import SQLWorkspace, SQLWorkspaceError, validate_read_only_sql


def make_dataset():
    return DatasetRegistry().register(
        pd.DataFrame({"region": ["North", "South", "North"], "sales": [10, 20, 30]}),
        source_filename="sales.csv",
        source_format="csv",
        original_path="memory://sales.csv",
    )


def test_accepts_select_and_cte():
    assert validate_read_only_sql("SELECT * FROM dataset;") == "SELECT * FROM dataset"
    assert validate_read_only_sql("WITH totals AS (SELECT 1 AS n) SELECT n FROM totals").startswith("WITH")


@pytest.mark.parametrize("sql", [
    "DROP TABLE dataset",
    "DELETE FROM dataset",
    "UPDATE dataset SET sales = 0",
    "CREATE TABLE x AS SELECT 1",
    "SELECT 1; SELECT 2",
    "SELECT * FROM read_csv('secret.csv')",
    "COPY (SELECT 1) TO 'out.csv'",
    "PRAGMA version",
    "ATTACH 'other.db' AS other",
])
def test_rejects_mutating_multi_statement_and_external_sql(sql):
    with pytest.raises(SQLWorkspaceError):
        validate_read_only_sql(sql)


def test_runs_query_against_registered_dataset():
    dataset = make_dataset()
    workspace = SQLWorkspace([dataset])
    try:
        view = workspace.dataset_views[dataset.dataset_id]
        workspace.connection.execute(f'CREATE VIEW dataset AS SELECT * FROM "{view}"')
        result = workspace.run("SELECT region, SUM(sales) AS total FROM dataset GROUP BY region ORDER BY total DESC")
        assert result.dataframe.to_dict("records") == [
            {"region": "North", "total": 40},
            {"region": "South", "total": 20},
        ]
        assert result.row_count == 2
    finally:
        workspace.close()


def test_result_limit_is_enforced():
    dataset = make_dataset()
    workspace = SQLWorkspace([dataset], max_result_rows=2)
    try:
        result = workspace.run("SELECT * FROM range(10)")
        assert result.row_count == 2
        assert result.truncated is True
    finally:
        workspace.close()


def test_external_access_is_disabled():
    dataset = make_dataset()
    workspace = SQLWorkspace([dataset])
    try:
        with pytest.raises(SQLWorkspaceError):
            workspace.run("SELECT * FROM read_csv_auto('/etc/passwd')")
    finally:
        workspace.close()
