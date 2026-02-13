"""
Streamlit Chat App - Ollama Cloud + MCP Integration
Connects to Ollama Cloud for LLM and MCP server for MLOps tools.
"""

import os
import json
import asyncio

import streamlit as st
import requests
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

# ── Configuration ──
OLLAMA_URL = os.environ.get("OLLAMA_URL", "https://api.ollama.com")
MCP_URL = os.environ.get("MCP_URL", "https://mcp-server-583636252325.europe-west1.run.app/mcp")
ADMIN_USER = os.environ.get("ADMIN_USER", "admin")
ADMIN_PASS = os.environ.get("ADMIN_PASS", "admin")

st.set_page_config(page_title="MotoTelemetry Chat", layout="wide")


# ═══════════════════════════════════════════════════════════
#  Auth
# ═══════════════════════════════════════════════════════════

def login_page():
    st.title("MotoTelemetry - Connexion")
    with st.form("login_form"):
        username = st.text_input("Utilisateur")
        password = st.text_input("Mot de passe", type="password")
        submitted = st.form_submit_button("Se connecter")
        if submitted:
            if username == ADMIN_USER and password == ADMIN_PASS:
                st.session_state["authenticated"] = True
                st.session_state["username"] = username
                st.rerun()
            else:
                st.error("Identifiants incorrects")


# ═══════════════════════════════════════════════════════════
#  Ollama Cloud helpers
# ═══════════════════════════════════════════════════════════

def _ollama_headers() -> dict:
    """Build request headers with Ollama Cloud API key if set."""
    headers = {"Content-Type": "application/json"}
    api_key = st.session_state.get("ollama_api_key", "")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def get_ollama_models():
    """Fetch available models from Ollama Cloud."""
    try:
        resp = requests.get(
            f"{OLLAMA_URL}/api/tags",
            headers=_ollama_headers(),
            timeout=15,
        )
        resp.raise_for_status()
        models = resp.json().get("models", [])
        return [m["name"] for m in models]
    except Exception as e:
        st.error(f"Impossible de contacter Ollama: {e}")
        return []


def ollama_chat(model: str, messages: list, tools: list | None = None):
    """Send a chat request to Ollama Cloud and return the response."""
    payload = {"model": model, "messages": messages, "stream": False}
    if tools:
        payload["tools"] = tools
    resp = requests.post(
        f"{OLLAMA_URL}/api/chat",
        json=payload,
        headers=_ollama_headers(),
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()


# ═══════════════════════════════════════════════════════════
#  MCP helpers
# ═══════════════════════════════════════════════════════════

async def fetch_mcp_tools():
    """Connect to MCP server and fetch available tools."""
    async with streamablehttp_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools_result = await session.list_tools()
            return tools_result.tools


async def call_mcp_tool(tool_name: str, arguments: dict):
    """Execute a tool on the MCP server."""
    async with streamablehttp_client(MCP_URL) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(tool_name, arguments)
            return result


def mcp_tools_to_ollama_format(mcp_tools) -> list:
    """Convert MCP tool definitions to Ollama tool format."""
    ollama_tools = []
    for tool in mcp_tools:
        ollama_tool = {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description or "",
                "parameters": tool.inputSchema if tool.inputSchema else {"type": "object", "properties": {}},
            },
        }
        ollama_tools.append(ollama_tool)
    return ollama_tools


def run_async(coro):
    """Run an async coroutine from sync context."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ═══════════════════════════════════════════════════════════
#  Main chat page
# ═══════════════════════════════════════════════════════════

def chat_page():
    # ── Sidebar ──
    with st.sidebar:
        st.header(f"Bonjour {st.session_state['username']}")

        # Ollama Cloud API key
        st.subheader("Ollama Cloud")
        api_key = st.text_input(
            "API Key Ollama",
            value=st.session_state.get("ollama_api_key", ""),
            type="password",
            help="Cle API de votre compte Ollama Cloud",
        )
        if api_key != st.session_state.get("ollama_api_key", ""):
            st.session_state["ollama_api_key"] = api_key
            st.rerun()

        st.divider()

        # Model selection
        models = get_ollama_models()
        if not models:
            st.warning("Aucun modele disponible. Verifiez votre API key Ollama.")
            st.stop()
        selected_model = st.selectbox("Modele", models)

        st.divider()

        # Load MCP tools
        if "mcp_tools" not in st.session_state:
            with st.spinner("Chargement des outils MCP..."):
                try:
                    mcp_tools = run_async(fetch_mcp_tools())
                    st.session_state["mcp_tools"] = mcp_tools
                    st.session_state["ollama_tools"] = mcp_tools_to_ollama_format(mcp_tools)
                except Exception as e:
                    st.error(f"Erreur MCP: {e}")
                    st.session_state["mcp_tools"] = []
                    st.session_state["ollama_tools"] = []

        if st.session_state.get("mcp_tools"):
            st.subheader("Outils MCP")
            for tool in st.session_state["mcp_tools"]:
                st.caption(f"**{tool.name}** - {tool.description[:80]}...")

        if st.button("Recharger les outils"):
            if "mcp_tools" in st.session_state:
                del st.session_state["mcp_tools"]
            st.rerun()

        if st.button("Nouvelle conversation"):
            st.session_state["messages"] = []
            st.rerun()

        if st.button("Se deconnecter"):
            st.session_state.clear()
            st.rerun()

    # ── Chat area ──
    st.title("MotoTelemetry Chat")

    if "messages" not in st.session_state:
        st.session_state["messages"] = []

    # Display chat history
    for msg in st.session_state["messages"]:
        if msg["role"] == "tool":
            continue
        with st.chat_message(msg["role"]):
            st.markdown(msg.get("content", ""))

    # User input
    if prompt := st.chat_input("Posez votre question..."):
        st.session_state["messages"].append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Reflexion..."):
                response = process_chat(selected_model)
            st.markdown(response)


def process_chat(model: str) -> str:
    """Process chat with Ollama, handling MCP tool calls."""
    messages = st.session_state["messages"]
    tools = st.session_state.get("ollama_tools", [])

    # First call to Ollama
    result = ollama_chat(model, messages, tools if tools else None)
    msg = result.get("message", {})

    # Handle tool calls (loop until no more tool calls)
    max_iterations = 5
    iteration = 0

    while msg.get("tool_calls") and iteration < max_iterations:
        iteration += 1

        # Add assistant message with tool calls
        messages.append(msg)

        for tool_call in msg["tool_calls"]:
            fn = tool_call["function"]
            tool_name = fn["name"]
            tool_args = fn["arguments"]

            st.info(f"Appel outil: **{tool_name}**({json.dumps(tool_args, ensure_ascii=False)})")

            # Execute via MCP
            try:
                mcp_result = run_async(call_mcp_tool(tool_name, tool_args))
                # Extract text content from MCP result
                tool_output = ""
                for content in mcp_result.content:
                    if hasattr(content, "text"):
                        tool_output += content.text
                    else:
                        tool_output += str(content)
            except Exception as e:
                tool_output = f"Erreur lors de l'appel a {tool_name}: {e}"

            # Add tool result to conversation
            messages.append({"role": "tool", "content": tool_output})

        # Call Ollama again with tool results
        result = ollama_chat(model, messages, tools)
        msg = result.get("message", {})

    # Final response
    content = msg.get("content", "Pas de reponse.")
    messages.append({"role": "assistant", "content": content})
    return content


# ═══════════════════════════════════════════════════════════
#  App entry point
# ═══════════════════════════════════════════════════════════

if st.session_state.get("authenticated"):
    chat_page()
else:
    login_page()
