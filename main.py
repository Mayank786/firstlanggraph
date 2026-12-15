import time
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from langchain_core.messages import HumanMessage

from graph import agent_app

app = FastAPI(
    title="Stateful Research Agent API",
    description="A conversational AI agent with persistent SQLite memory and live web search."
)

# Store request timestamps per IP address to prevent API spam
user_requests = {}
MAX_REQUESTS_PER_HOUR = 20


def verify_rate_limit(ip: str):
    now = time.time()
    one_hour_ago = now - 3600

    # Keep only timestamps from the last 60 minutes
    recent_calls = [t for t in user_requests.get(ip, []) if t > one_hour_ago]

    if len(recent_calls) >= MAX_REQUESTS_PER_HOUR:
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded (20 requests/hour). Please try again later."
        )

    recent_calls.append(now)
    user_requests[ip] = recent_calls


# Expected JSON body for incoming chat messages
class MessageInput(BaseModel):
    message: str
    thread_id: str = "demo-user-1"


# Send anyone opening the root URL straight to the interactive Swagger docs
@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse(url="/docs")


# Main endpoint to send a message and get a response from the agent
@app.post("/chat")
def send_message(payload: MessageInput, request: Request):
    # Read real visitor IP forwarded by Nginx
    forwarded_for = request.headers.get("X-Forwarded-For")
    client_ip = forwarded_for.split(",")[0].strip() if forwarded_for else (
        request.client.host if request.client else "unknown"
    )
    verify_rate_limit(client_ip)

    # thread_id tells SQLite which user's conversation history to load/save
    config = {"configurable": {"thread_id": payload.thread_id}}

    try:
        output = agent_app.invoke(
            {"messages": [HumanMessage(content=payload.message)]},
            config=config
        )
        # Grab the final text reply from the end of the message list
        bot_reply = output["messages"][-1].content

        return {
            "thread_id": payload.thread_id,
            "reply": bot_reply
        }
    except Exception as err:
        raise HTTPException(status_code=500, detail=str(err))


# Endpoint to inspect all saved messages for a specific thread_id
@app.get("/history/{thread_id}")
def view_history(thread_id: str):
    config = {"configurable": {"thread_id": thread_id}}
    saved_state = agent_app.get_state(config)

    # Return an empty list if no conversation exists for this thread yet
    if not saved_state.values:
        return {"thread_id": thread_id, "messages": []}

    # Filter out empty internal tool-call messages and format cleanly
    chat_log = []
    for msg in saved_state.values["messages"]:
        if msg.content:
            chat_log.append({
                "sender": msg.type,
                "text": msg.content
            })

    return {"thread_id": thread_id, "messages": chat_log}