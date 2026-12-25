"""Read-only SQL workspace for uploaded and transformed datasets."""

from __future__ import annotations

import streamlit as st

from app.frontend.components.datasets import get_registry
from app.tools.sql_workspace import SQLWorkspace, SQLWorkspaceError


def render() -> None:
    st.title("SQL Workspace")
    st.write("Query your uploaded datasets with SQL. This workspace is read-only: it cannot change your files or datasets.")

    datasets = get_registry().all()
    if not datasets:
        st.info("Upload a CSV, Excel, JSON, or Parquet dataset first. Then return here to query it.")
        return

    labels = {
        f"{item.name} · {item.summary.rows:,} rows × {item.summary.columns:,} columns · {item.dataset_id[:8]}": item
        for item in datasets
    }
    selected_label = st.selectbox("Main dataset", list(labels), key="sql_selected_dataset")
    selected = labels[selected_label]

    with st.expander("Available tables and columns", expanded=True):
        st.markdown("- `dataset` — the dataset selected above")
        st.markdown("- `ds_<id>` — each registered dataset/version, using the short ID shown below")
        for item in datasets:
            suffix = "".join(char for char in item.dataset_id if char.isalnum())[:16].lower()
            st.markdown(f"**`ds_{suffix}`** — {item.name}")
            st.caption(", ".join(str(column) for column in item.dataframe.columns))

    sql = st.text_area(
        "SQL query",
        value="SELECT *\nFROM dataset\nLIMIT 100",
        height=190,
        help="Only one SELECT query or WITH ... SELECT query is allowed.",
        key="sql_query_text",
    )
    run_clicked = st.button("Run query", type="primary", key="run_sql_query")

    if run_clicked:
        workspace = None
        try:
            workspace = SQLWorkspace(datasets)
            selected_view = workspace.dataset_views[selected.dataset_id]
            workspace.connection.execute(
                f'CREATE VIEW "dataset" AS SELECT * FROM "{selected_view}"'
            )
            result = workspace.run(sql)
            st.session_state["sql_last_result"] = result.dataframe
            st.session_state["sql_last_meta"] = {
                "rows": result.row_count,
                "elapsed_ms": result.elapsed_ms,
                "truncated": result.truncated,
                "dataset": selected.name,
            }
            st.success(f"Query completed: {result.row_count:,} rows in {result.elapsed_ms:.1f} ms.")
        except SQLWorkspaceError as exc:
            st.error(str(exc))
        finally:
            if workspace is not None:
                workspace.close()

    result_df = st.session_state.get("sql_last_result")
    metadata = st.session_state.get("sql_last_meta")
    if result_df is not None and metadata:
        st.subheader("Query results")
        st.caption(f"Main dataset at execution: {metadata['dataset']}")
        if metadata["truncated"]:
            st.warning("Results were limited to 10,000 rows. Add a LIMIT or aggregate in SQL to narrow the output.")
        st.dataframe(result_df, use_container_width=True, hide_index=True)
        st.download_button(
            "Download results as CSV",
            data=result_df.to_csv(index=False).encode("utf-8-sig"),
            file_name="sql_query_results.csv",
            mime="text/csv",
        )
