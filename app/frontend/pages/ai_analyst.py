"""Conversational AI analyst page with real Gemini tool calling."""

from __future__ import annotations

import streamlit as st

from app.agents.gemini_agent import GeminiAPIError, run_analyst
from app.config import load_settings
from app.frontend.components.datasets import get_registry


def render() -> None:
    st.title("AI Analyst")
    st.caption("Ask questions about your data. Gemini can call verified Python analysis tools and explain their results.")
    datasets = get_registry().all()
    if not datasets:
        st.info("Upload a dataset first. Then come back here to ask questions about it.")
        st.caption("Use the Upload data page from the sidebar to add a dataset.")
        return

    settings = load_settings()
    # Credentials are read only on the server from .env / environment variables.
    # Never collect, store in session state, or render the API key in the browser.
    api_key = settings.llm_api_key
    model = settings.llm_model or "gemini-3.8-flash"
    labels = {f"{item.name} · {item.summary.rows:,} rows × {item.summary.columns:,} columns": item for item in datasets}
    selected_label = st.selectbox("Active dataset", list(labels), key="analyst_dataset")
    selected = labels[selected_label]

    if not api_key:
        st.error("Gemini is not configured. Add GEMINI_API_KEY=your_key to the .env file in the project root, save it, and restart Streamlit. The key will not be shown in the app.")
        return

    st.markdown(
        "<div class='daa-note'>The agent can inspect columns, calculate statistics, count values, calculate correlations, "
        "and run safe read-only SQL. Dataset calculations are performed by Python tools—not guessed by the LLM.</div>",
        unsafe_allow_html=True,
    )
    chat_key = f"analyst_chat_{selected.dataset_id}"
    if chat_key not in st.session_state:
        st.session_state[chat_key] = []
    messages = st.session_state[chat_key]

    if not messages:
        st.markdown("#### Try asking")
        prompts = [
            "Give me an overview of this dataset.",
            "Which columns have the most missing values?",
            "Show me the top 10 most common values in the first categorical column.",
            "Find the strongest relationship between two numerical columns.",
        ]
        cols = st.columns(2)
        for index, prompt in enumerate(prompts):
            if cols[index % 2].button(prompt, key=f"starter_{selected.dataset_id}_{index}", use_container_width=True):
                st.session_state[f"pending_prompt_{selected.dataset_id}"] = prompt
                st.rerun()

    for index, message in enumerate(messages):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            if message.get("tools"):
                with st.expander(f"Tools used ({len(message['tools'])})"):
                    for tool in message["tools"]:
                        st.write(f"**{tool['tool']}** · {tool['status']}")
                        st.json(tool.get("arguments", {}))
                        if tool.get("status") == "success":
                            st.json(tool.get("result", {}))
                        else:
                            st.error(tool.get("error", "Tool failed"))

    pending = st.session_state.pop(f"pending_prompt_{selected.dataset_id}", None)
    prompt = st.chat_input("Ask a question about your dataset…")
    user_message = prompt or pending
    if user_message:
        history = [{"role": item["role"], "content": item["content"]} for item in messages if item.get("content")]
        messages.append({"role": "user", "content": user_message})
        with st.chat_message("user"):
            st.markdown(user_message)
        with st.chat_message("assistant"):
            with st.spinner("Analysing your data…"):
                try:
                    result = run_analyst(user_message, selected.dataframe, api_key, model, history=history)
                    st.markdown(result.answer)
                    if result.tool_calls:
                        with st.expander(f"Tools used ({len(result.tool_calls)})", expanded=False):
                            for tool in result.tool_calls:
                                st.write(f"**{tool['tool']}** · {tool['status']}")
                                st.json(tool.get("arguments", {}))
                                if tool["status"] == "success":
                                    st.json(tool.get("result", {}))
                                else:
                                    st.error(tool.get("error", "Tool failed"))
                    messages.append({"role": "assistant", "content": result.answer, "tools": result.tool_calls})
                except GeminiAPIError as exc:
                    st.error(str(exc))
                    messages.append({"role": "assistant", "content": f"I couldn't complete that request: {exc}", "tools": []})
                except Exception:
                    st.error("An unexpected error occurred. Check the application logs for details.")
                    messages.append({"role": "assistant", "content": "An unexpected error occurred. Please try again.", "tools": []})

    if messages and st.button("Clear conversation", key=f"clear_chat_{selected.dataset_id}"):
        st.session_state[chat_key] = []
        st.rerun()
