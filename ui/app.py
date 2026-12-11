import os

import httpx
import streamlit as st

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")
API_TOKEN = os.environ.get("API_TOKEN", "")
TIMEOUT = 90


class ApiError(Exception):
    """The API answered with an error or could not be reached; detail is safe to show."""

    def __init__(self, status: int | None, detail: str):
        super().__init__(detail)
        self.status = status
        self.detail = detail


def error_detail(response: httpx.Response) -> str:
    """FastAPI puts the reason into {"detail": ...}; a proxy may return HTML instead."""
    try:
        return str(response.json()["detail"])
    except (ValueError, KeyError):
        return response.text[:200]


def call_api(path: str, payload: dict) -> dict:
    """POST JSON to the API with the server-side token and return the JSON body."""
    try:
        response = httpx.post(
            f"{API_URL}{path}",
            json=payload,
            headers={"Authorization": f"Bearer {API_TOKEN}"},
            timeout=TIMEOUT,
        )
    except httpx.HTTPError as exc:
        raise ApiError(None, f"API unreachable: {exc}") from exc
    if response.is_error:
        raise ApiError(response.status_code, error_detail(response))
    return response.json()


def start_new_conversation() -> None:
    st.session_state.conversation_id = None
    st.session_state.history = []


st.set_page_config(page_title="Customer Resolution Agent", page_icon="🛒")
st.title("Customer Resolution Agent")
st.caption('Demo store based on τ-bench retail. Try: "I want to cancel an order".')

if "history" not in st.session_state:
    start_new_conversation()

with st.sidebar:
    st.button("New conversation", on_click=start_new_conversation)
    st.caption(f"Conversation: {st.session_state.conversation_id or '—'}")

for message in st.session_state.history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input("Write to support"):
    st.session_state.history.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            with st.spinner("Agent is working..."):
                data = call_api(
                    "/chat",
                    {"conversation_id": st.session_state.conversation_id,
                        "message": prompt},
                )
        except ApiError as err:
            if err.status == 404:
                start_new_conversation()
                st.warning(
                    "The server restarted and lost this conversation. Please send your message again.")
            else:
                st.error(err.detail)
            st.stop()

        st.session_state.conversation_id = data["conversation_id"]
        if data.get("approval"):
            reply = f"⏳ Waiting for operator approval:\n\n```\n{data['approval']['preview']}\n```"
        else:
            reply = data["reply"]
        st.markdown(reply)

    st.session_state.history.append({"role": "assistant", "content": reply})
    st.rerun()
