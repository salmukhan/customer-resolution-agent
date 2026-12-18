"""Streamlit chat client for the Customer Resolution Agent API."""

import os

import httpx
import streamlit as st

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")
API_TOKEN = os.environ.get("API_TOKEN", "")
TIMEOUT = 90
AVATARS = {"operator": "🧑‍💼"}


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
    st.session_state.pending = None
    st.session_state.handed_off = False


def say(role: str, content: str) -> None:
    st.session_state.history.append({"role": role, "content": content})


def handle_response(data: dict) -> None:
    """Store one API answer (from /chat or /approvals) in the session state."""
    st.session_state.conversation_id = data["conversation_id"]
    st.session_state.pending = data.get("approval")
    st.session_state.handed_off = data.get("handoff", False)
    if st.session_state.pending:
        say(
            "assistant",
            f"⏳ This action needs operator approval: `{st.session_state.pending['tool']}`",
        )
    elif data.get("reply"):
        say("assistant", data["reply"])


def handle_error(err: ApiError) -> None:
    if err.status == 404:
        start_new_conversation()
        st.warning("The server restarted and lost this conversation. Please start again.")
    else:
        st.error(err.detail)


def send(path: str, payload: dict) -> None:
    """Call the API, store the answer and redraw; on failure show the error and stop."""
    try:
        with st.spinner("Agent is working..."):
            data = call_api(path, payload)
    except ApiError as err:
        handle_error(err)
        st.stop()
    handle_response(data)
    st.rerun()


st.set_page_config(page_title="Customer Resolution Agent", page_icon="🛒")
st.title("Customer Resolution Agent")
st.caption('Demo store based on τ-bench retail. Try: "I want to cancel an order".')

if "history" not in st.session_state:
    start_new_conversation()

with st.sidebar:
    st.button("New conversation", on_click=start_new_conversation)
    st.caption(f"Conversation: {st.session_state.conversation_id or '—'}")

for message in st.session_state.history:
    with st.chat_message(message["role"], avatar=AVATARS.get(message["role"])):
        st.markdown(message["content"])

pending = st.session_state.pending
if pending:
    with st.container(border=True):
        st.markdown("**🧑‍💼 Operator approval required**")
        st.caption("Demo: you play both the customer and the operator.")
        st.code(pending["preview"], language=None)
        approve_col, reject_col = st.columns(2)
        if approve_col.button("Approve", type="primary", key=f"approve-{pending['id']}"):
            say("operator", "✅ Approved")
            send(f"/approvals/{pending['id']}", {"approved": True})
        if reject_col.button("Reject", key=f"reject-{pending['id']}"):
            say("operator", "❌ Rejected")
            send(f"/approvals/{pending['id']}", {"approved": False})

if st.session_state.handed_off:
    st.info(
        "🧑‍💼 This conversation was handed off to a human agent. Start a new conversation to continue."
    )

input_locked = bool(pending) or st.session_state.handed_off
if prompt := st.chat_input("Write to support", disabled=input_locked, max_chars=2000):
    say("user", prompt)
    with st.chat_message("user"):
        st.markdown(prompt)
    send("/chat", {"conversation_id": st.session_state.conversation_id, "message": prompt})
