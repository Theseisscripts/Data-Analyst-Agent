# Data Analyst Agent (DAAGENT)

DAAGENT is a Streamlit-based data analysis workspace. Users can upload datasets, inspect and clean data, create visualizations, run safe SQL, extract permitted public-web data, and ask a Gemini-powered AI analyst questions about the active dataset.

## Product scope

- Upload CSV, Excel, JSON, and Parquet datasets.
- Profile datasets: dimensions, column types, missing values, duplicates, descriptive statistics, correlations, outliers, and categorical frequencies.
- Clean data through explicit, versioned operations while preserving the original upload.
- Create Plotly visualizations.
- Run read-only DuckDB SQL against registered datasets.
- Extract content and tables from local HTML files.
- Scrape permitted public pages with URL validation, robots checks, rate limits, bounded redirects/pagination, and optional Playwright rendering.
- Ask natural-language questions through Gemini function calling. The model can request registered tools for dataset overview, column statistics, value counts, correlations, and read-only SQL. Tool results are computed by Python and shown in the conversation.
- Export selected tables and SQL results as CSV; download extracted HTML content as JSON.

Machine-learning model training, hyperparameter optimization, and model deployment are intentionally outside the scope of this application.

## Architecture

The application runs as **one Streamlit process**. There is no separate FastAPI backend server and no second terminal to keep running. Streamlit handles the UI and calls modular Python services/tools directly.

```text
Streamlit UI / navigation
        |
        v
Python application and session dataset registry
        |
        +--> Data tools: Pandas / NumPy / Plotly
        |
        +--> SQL tools: DuckDB (read-only)
        |
        +--> Web tools: Requests / BeautifulSoup / optional Playwright
        |
        `--> Gemini agent: function calling -> allowlisted Python tools -> real results
```

Gemini does not receive arbitrary Python or shell execution access. It can only request the functions explicitly declared in `app/agents/gemini_agent.py`. The app executes those functions locally, sends their results back to Gemini, and displays the tool audit. If the API fails, the app displays the actual error instead of silently returning a fabricated AI response.

## Gemini API setup

1. Create an API key in [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Copy `.env.example` to `.env`.
3. Set the key and model:

```env
GEMINI_API_KEY=your_actual_key_here
GEMINI_MODEL=gemini-3.8-flash
```

4. Never commit `.env` or share your API key.
5. Open Settings in the app and run both **Test API connection** and **Test AI tool calling**.

You can also enter a key in the Settings page for the current browser session. For Streamlit Community Cloud, add `GEMINI_API_KEY` and `GEMINI_MODEL` in the app's Secrets settings rather than committing credentials.

If your account does not have access to the default model, use a model name enabled for your key.

## Local setup (Windows PowerShell)

Run these commands from the DAAGENT project folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pytest
streamlit run app/main.py
```

Only one terminal is required. Streamlit runs the UI and invokes the backend Python modules in the same process.

If PowerShell blocks virtual-environment activation, you can run the environment's Python directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

## Project structure

```text
DAAGENT/
├── app/
│   ├── agents/          # Gemini function-calling agent
│   ├── frontend/        # Streamlit pages and shared components
│   ├── models/          # Dataset and result models
│   ├── services/        # Dataset registry and storage
│   ├── tools/           # Ingestion, profiling, cleaning, SQL, scraping, charts
│   ├── config.py
│   └── main.py          # Single application entry point
├── data/
├── reports/
├── tests/
├── .streamlit/
├── .env.example
├── requirements.txt
└── README.md
```

## Important behavior and limitations

- Datasets are held in the active Streamlit session. Refreshing or ending the session can clear the in-memory dataset registry.
- Original uploaded files are stored separately from transformed working copies.
- SQL accepts one read-only SELECT/CTE statement and blocks data modification and external file/network access.
- The scraper is limited to permitted public HTML. It does not bypass logins, paywalls, CAPTCHAs, or robots restrictions.
- Gemini is required for natural-language AI chat; deterministic profiling, cleaning, charts, uploads, and SQL do not require an API key.
- API quotas, model availability, network connectivity, and key restrictions are controlled by Google and the user's AI Studio project.
