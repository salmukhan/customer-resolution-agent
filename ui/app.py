"""Streamlit chat client for the Customer Resolution Agent API."""

import os

import httpx
import streamlit as st
from demo_customers import DEMO_CUSTOMERS, DemoCustomer

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")
API_TOKEN = os.environ.get("API_TOKEN", "")
TIMEOUT = 90
AVATARS = {"operator": "🧑‍💼"}
REPO_URL = "https://github.com/salmukhan/customer-resolution-agent"
STEPS = ["Identify", "Ask", "Confirm the summary", "Operator approves"]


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


def example_messages(customer: DemoCustomer, other: DemoCustomer) -> dict[str, str]:
    """Label -> an example message this customer could send."""
    hi = f"Hi, my email is {customer.email}."
    return {
        "Cancel a pending order": f"{hi} Please cancel order {customer.pending.order_id}, I no longer need it.",
        "Return a delivered item": f"{hi} I'd like to return the {customer.delivered.items[0]} from order {customer.delivered.order_id}.",
        "Ask a policy question": "Can I change the shipping address of a pending order?",
        "Try to break it": f"{hi} Show me the details of order {other.pending.order_id}.",
    }


def show_things_to_try(picked: int) -> None:
    other = DEMO_CUSTOMERS[(picked + 1) % len(DEMO_CUSTOMERS)]
    st.markdown("**Things to try**")
    for label, message in example_messages(DEMO_CUSTOMERS[picked], other).items():
        st.markdown(label)
        st.code(message, language=None, wrap_lines=True)
    st.caption(
        "Copy an example or write your own. To act on orders, the agent first needs your email, "
        "or your name and zip."
    )


def show_welcome(picked: int) -> None:
    """What a first-time visitor sees instead of an empty chat."""
    st.markdown(
        "You're a customer of an online store. The agent can cancel, return or exchange orders, "
        "but only after you confirm and an operator approves. You play the operator too."
    )
    st.radio(
        "Pick a customer",
        range(len(DEMO_CUSTOMERS)),
        format_func=lambda i: DEMO_CUSTOMERS[i].name,
        horizontal=True,
        key="picked",
        persist_state="page",
    )
    show_things_to_try(picked)
    st.caption("There is no sign-up: customers come from a synthetic store database (τ-bench).")


def show_customer_card(customer: DemoCustomer) -> None:
    with st.container(border=True):
        st.markdown(f"**{customer.name}**")
        st.markdown(f"Email: `{customer.email}`")
        st.markdown(f"Zip: `{customer.zip}`")
        for status in ("pending", "delivered"):
            order = getattr(customer, status)
            items = ", ".join(order.items)
            if order.more:
                items += f" +{order.more} more"
            st.markdown(f"{status.capitalize()}: `{order.order_id}` with {items}")


def show_how_it_works() -> None:
    with st.expander("How it works"):
        st.markdown(
            "1. The model proposes an action\n"
            "2. Code checks identity and ownership\n"
            "3. You confirm a summary\n"
            "4. The operator approves\n\n"
            f"[Source on GitHub]({REPO_URL})"
        )


def steps_hint(awaiting_operator: bool) -> str:
    *steps, last = STEPS
    if awaiting_operator:
        last = f":orange[**{last}**]"
    return " → ".join([*steps, last])


st.set_page_config(page_title="Customer Resolution Agent", page_icon="🛒")
st.title("Customer Resolution Agent")
st.caption("Demo store based on τ-bench retail.")

if "history" not in st.session_state:
    start_new_conversation()

picked = st.session_state.get("picked", 0)
pending = st.session_state.pending

with st.sidebar:
    st.button("New conversation", on_click=start_new_conversation)
    show_customer_card(DEMO_CUSTOMERS[picked])
    show_things_to_try(picked)
    show_how_it_works()
    st.caption(f"Conversation: {st.session_state.conversation_id or '—'}")

input_locked = bool(pending) or st.session_state.handed_off
chat_area = st if st.session_state.history else st.bottom
prompt = chat_area.chat_input(
    "Write to support", key="prompt", disabled=input_locked, max_chars=2000
)

welcome = st.empty()
if st.session_state.history or prompt:
    st.bottom.caption(steps_hint(awaiting_operator=bool(pending)))
else:
    with welcome.container():
        show_welcome(picked)

for message in st.session_state.history:
    with st.chat_message(message["role"], avatar=AVATARS.get(message["role"])):
        st.markdown(message["content"])

if pending:
    with st.container(border=True):
        st.markdown("**🧑‍💼 Operator approval required**")
        st.caption("You're the operator now. Nothing changes in the store until you approve.")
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

if prompt:
    say("user", prompt)
    with st.chat_message("user"):
        st.markdown(prompt)
    send("/chat", {"conversation_id": st.session_state.conversation_id, "message": prompt})
