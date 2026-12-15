import sqlite3
from typing import Annotated
from typing_extensions import TypedDict

from langchain_groq import ChatGroq
from langchain_tavily import TavilySearch
from langgraph.graph import StateGraph, START
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.sqlite import SqliteSaver

# Define what data flows through the graph at every step.
class AgentState(TypedDict):
    messages: Annotated[list, add_messages]

# Limit to 1 concise search result so we never exceed free-tier token limits
web_search = TavilySearch(max_results=1)
tools = [web_search]

# Use llama-3.1-8b-instant for fast responses and generous free-tier TPM limits
llm = ChatGroq(model="llama-3.1-8b-instant", temperature=0)
llm_with_tools = llm.bind_tools(tools)

# Step 1 (Model Node): Send only the last 6 messages so long threads stay under token limits
def call_model(state: AgentState):
    recent_messages = state["messages"][-6:]
    reply = llm_with_tools.invoke(recent_messages)
    return {"messages": [reply]}

# Step 2 (Tools Node): Run web search whenever the LLM asks for it
run_tools = ToolNode(tools=tools)

# Build and compile the LangGraph workflow with persistent SQLite memory
workflow = StateGraph(AgentState)
workflow.add_node("model", call_model)
workflow.add_node("tools", run_tools)

workflow.add_edge(START, "model")
workflow.add_conditional_edges("model", tools_condition)
workflow.add_edge("tools", "model")

db_conn = sqlite3.connect("chat_memory.sqlite", check_same_thread=False)
checkpointer = SqliteSaver(db_conn)
agent_app = workflow.compile(checkpointer=checkpointer)
