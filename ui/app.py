"""Streamlit chat client for the Customer Resolution Agent API."""

import os

import httpx
import streamlit as st
from demo_customers import DEMO_CUSTOMERS
from store import (
    build_examples,
    customer_label,
    customer_orders,
    customers_by_email,
    full_name,
    items_summary,
    load_store,
)

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")
API_TOKEN = os.environ.get("API_TOKEN", "")
TIMEOUT = 90
AVATARS = {"operator": "🧑‍💼"}
REPO_URL = "https://github.com/salmukhan/customer-resolution-agent"
FEATURED = [customer.email for customer in DEMO_CUSTOMERS]
ALL_CUSTOMERS = "all"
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


@st.cache_resource(show_spinner=False)
def cached_store() -> dict:
    return load_store()


def selected_customer(customers: dict[str, dict]) -> dict:
    """The customer behind the picker, also while the picker itself is not on screen."""
    email = st.session_state.get("picked", FEATURED[0])
    if email == ALL_CUSTOMERS:
        email = st.session_state.get("searched", next(iter(customers)))
    return customers[email]


def show_customer_picker(customers: dict[str, dict], db: dict) -> None:
    all_label = f"All {len(customers)} customers"
    st.radio(
        "Pick a customer",
        [*FEATURED, ALL_CUSTOMERS],
        format_func=lambda o: all_label if o == ALL_CUSTOMERS else full_name(customers[o]),
        horizontal=True,
        key="picked",
        persist_state="page",
    )
    if st.session_state.picked == ALL_CUSTOMERS:
        st.selectbox(
            "Search by name or email",
            list(customers),
            format_func=lambda email: customer_label(customers[email], db),
            key="searched",
            persist_state="page",
        )


def show_things_to_try(customer: dict, db: dict) -> None:
    examples = build_examples(customer, db)
    st.markdown("**Things to try**")
    if examples.note:
        st.caption(examples.note)
    for label, message in examples.messages.items():
        st.markdown(label)
        st.code(message, language=None, wrap_lines=True)
    st.caption(
        "Copy an example or write your own. To act on orders, the agent first needs your email, "
        "or your name and zip."
    )


def show_welcome(customer: dict, customers: dict[str, dict], db: dict) -> None:
    """What a first-time visitor sees instead of an empty chat."""
    st.markdown(
        "You're a customer of an online store. The agent can cancel, return or exchange orders, "
        "but only after you confirm and an operator approves. You play the operator too."
    )
    show_customer_picker(customers, db)
    show_things_to_try(customer, db)
    st.caption("There is no sign-up: customers come from a synthetic store database (τ-bench).")


def show_customer_card(customer: dict, db: dict) -> None:
    with st.container(border=True):
        st.markdown(f"**{full_name(customer)}**")
        st.markdown(f"Email: `{customer['email']}`")
        st.markdown(f"Zip: `{customer['address']['zip']}`")
        for order in customer_orders(customer, db):
            st.markdown(
                f"{order['status'].capitalize()}: `{order['order_id']}` with {items_summary(order)}"
            )
        if not customer["orders"]:
            st.markdown("No orders")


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

db = cached_store()
customers = customers_by_email(db)
customer = selected_customer(customers)
pending = st.session_state.pending

with st.sidebar:
    st.button("New conversation", on_click=start_new_conversation)
    show_customer_card(customer, db)
    show_things_to_try(customer, db)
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
        show_welcome(customer, customers, db)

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
