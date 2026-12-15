import sqlite3
from typing import Annotated
from typing_extensions import TypedDict

from langchain_groq import ChatGroq
from langchain_community.tools.tavily_search import TavilySearchResults
from langgraph.graph import StateGraph, START
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.checkpoint.sqlite import SqliteSaver


# Keep track of the conversation history as a list of messages.
# add_messages appends new messages instead of overwriting old ones.
class AgentState(TypedDict):
    messages: Annotated[list, add_messages]


# Set up the web search tool (grab top 2 results to keep responses fast)
web_search = TavilySearchResults(max_results=2)
tools = [web_search]

# Initialize the Groq model (automatically reads GROQ_API_KEY from EC2 environment)
llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)
llm_with_tools = llm.bind_tools(tools)


# Node 1: The main LLM step that reads the chat history and decides what to do
def call_model(state: AgentState):
    reply = llm_with_tools.invoke(state["messages"])
    return {"messages": [reply]}


# Node 2: Executes the web search tool whenever the LLM asks for it
run_tools = ToolNode(tools=tools)


# Build the workflow graph
workflow = StateGraph(AgentState)

# Register both nodes
workflow.add_node("model", call_model)
workflow.add_node("tools", run_tools)

# Start at the model node
workflow.add_edge(START, "model")

# After the model responds, check if it asked to use a tool.
# If yes -> go to "tools". If no -> finish and return the answer.
workflow.add_conditional_edges("model", tools_condition)

# Once the tool finishes searching, send the results back to the model
workflow.add_edge("tools", "model")


# Store chat history in a SQLite file directly on EC2's persistent EBS disk
db_conn = sqlite3.connect("chat_memory.sqlite", check_same_thread=False)
checkpointer = SqliteSaver(db_conn)

# Compile everything into a runnable LangGraph app
agent_app = workflow.compile(checkpointer=checkpointer)