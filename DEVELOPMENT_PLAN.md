# DAAGENT — Revised Development Plan

## Product decision

Keep DAAGENT focused on data understanding and analysis. Remove the Machine Learning Lab, model training, hyperparameter optimization, model comparison, and model deployment features. Keep Streamlit as the single application runtime; do not run a separate FastAPI server. Keep the code modular so data tools, agent logic, and UI remain independently testable.

## Current implementation

| Area | Status | Notes |
|---|---|---|
| Streamlit shell and navigation | Implemented | Single-process application with revised navigation and dark UI styling. |
| Dataset ingestion | Implemented | CSV, XLSX, JSON, Parquet; upload validation and session registry. |
| HTML extraction | Implemented | Local HTML document content and table extraction. |
| Public web scraping | Implemented | URL/redirect checks, robots policy, limits, optional Playwright. |
| Profiling and EDA | Implemented | Data quality, statistics, correlations, outliers, categorical frequencies. |
| Data cleaning | Implemented | Versioned working copies; originals remain unchanged. |
| Visualizations | Implemented | Plotly chart builders. |
| SQL workspace | Implemented | Read-only DuckDB with bounded output. |
| Gemini API integration | Implemented in code; live credentials required | Real REST generation requests, manual function-call dispatch, allowlisted tools, explicit API errors, connection and tool-calling tests in Settings. |
| AI Analyst chat UI | Implemented in code | Dataset selection, chat history, tool execution trace. |
| Reports | Deferred | Add only if it remains useful to the intended scope. |
| ML trainer / model deployment | Removed from scope | Not included in navigation or dependencies. |

## Revised architecture

```text
Streamlit (one process)
  |-- Dashboard / Upload / Data Explorer / AI Analyst / SQL / Web tools / Settings
  |-- Session dataset registry
  |-- Python service and tool modules
  `-- Gemini agent
        |-- Function declarations
        |-- Manual function-call dispatch
        |-- Allowlisted local data tools
        `-- Tool execution trace and final response
```

## Gemini tool contract

The AI Analyst exposes only these dataset tools: `get_dataset_overview`, `get_column_statistics`, `get_value_counts`, `get_correlation`, and `run_dataset_sql`. Tools validate exact column names, restrict result sizes, and use the existing read-only SQL workspace. No arbitrary code execution is available. The UI must distinguish provider failures from successful model responses.

## Validation checklist

1. Install dependencies in the project virtual environment.
2. Run `python -m compileall app tests`.
3. Run `python -m pytest`.
4. Start with `streamlit run app/main.py` (one terminal).
5. Upload a sample CSV and verify profile, cleaning, charts, and SQL.
6. Add a Gemini API key in `.env` or Settings.
7. Run both Settings checks: basic API connection and actual function/tool calling.
8. Ask the AI Analyst to inspect the dataset, calculate column statistics, count values, and run a safe SQL query. Confirm tool traces show actual successful execution.
9. Test invalid keys, unavailable models, quota/network errors, and invalid tool arguments. Confirm the app shows errors rather than fabricated answers.

## Known limitations

- A live Gemini request cannot be verified without the user's own valid API key and network access. Automated tests mock the provider responses and validate local tool dispatch.
- Dataset registry is session-scoped; persistence across browser sessions is a future enhancement.
- Report generation is not yet implemented.
