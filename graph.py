
from typing import TypedDict, List
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_core.messages import (
    HumanMessage,
    AIMessage,
    SystemMessage
)

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg_pool import ConnectionPool

from database import DATABASE_URL
from services.places import search_and_format


load_dotenv()


# 1. Initialize LLM
llm = ChatGroq(
    model="openai/gpt-oss-120b",
    temperature=0,
    streaming=True
)


# 2. Chatbot state
class ChatState(TypedDict):
    messages: List
    user_query: str
    intent: str
    search_query: str
    places: list
    response: str
    summary: str


# 3. Router
def router(state: ChatState):

    prompt = f"""
    You are an intent classifier.

    Classify the latest user message into one of three categories:

    chat: Normal conversation or general questions.

    search: User wants to find new places or perform a new place search.

    followup: User asks a question about places that were
    already fetched in the previous search.

    Previously fetched places:
    {state['places']}

    Return only one word: chat, search, or followup.
    """

    result = llm.invoke([
        SystemMessage(content=prompt),
        SystemMessage(content=f"Previous summary: {state['summary']}"),
        *state["messages"],
        HumanMessage(content=state["user_query"])
    ])

    intent = result.content.strip().lower()

    if intent not in ["chat", "search", "followup"]:
        intent = "chat"

    return {"intent": intent}


# 4. General chat
def chat_node(state: ChatState):

    prompt = """
    You are a friendly general-purpose conversational assistant.
    Answer the user's questions naturally and concisely.
    """

    result = llm.invoke([
        SystemMessage(content=prompt),
        SystemMessage(
            content=f"Previous conversation summary: {state['summary']}"
        ),
        *state["messages"],
        HumanMessage(content=state["user_query"])
    ])

    return {"response": result.content}


# 5. Extract place search query
def extract_search_query(state: ChatState):

    prompt = """
    You are a Google Places search query generator.

    Extract the user's place-search requirement.
    Return only a concise search query suitable for Google Places Text Search.

    Include the location if available in the conversation.
    Do not answer the user.
    """

    result = llm.invoke([
        SystemMessage(content=prompt),
        SystemMessage(
            content=f"Previous conversation summary: {state['summary']}"
        ),
        *state["messages"],
        HumanMessage(content=state["user_query"])
    ])

    return {"search_query": result.content.strip()}


# 6. Search Google Places
def search_node(state: ChatState):

    places = search_and_format(state["search_query"])

    return {"places": places}


# 7. Generate recommendations
def recommend_node(state: ChatState):

    prompt = """
    You are a local place recommendation assistant.

    Recommend places using ONLY the information provided below.

    Explain their ratings, locations and other available details.
    Do not invent reviews, prices, distances or information.
    If information is unavailable, say so.

    Keep the response conversational and easy to understand.
    """

    result = llm.invoke([
        SystemMessage(content=prompt),
        HumanMessage(
            content=f"""
            User query: {state['user_query']}

            Search results:
            {state['places']}
            """
        )
    ])

    return {"response": result.content}


# 8. Update conversation history
def update_history(state: ChatState):

    messages = state["messages"] + [
        HumanMessage(content=state["user_query"]),
        AIMessage(content=state["response"])
    ]

    summary = state["summary"]

    # Summarize when conversation exceeds 20 messages
    if len(messages) > 20:

        old_messages = messages[:-4]
        recent_messages = messages[-4:]

        prompt = """
        Summarize the conversation.
        Preserve important user preferences, requirements,
        locations and context needed for future questions.
        Combine the previous summary with the new conversation.
        Keep it concise.
        """

        result = llm.invoke([
            SystemMessage(content=prompt),
            HumanMessage(content=f"""
                Previous summary: {summary}
                Older messages: {old_messages}
            """)
        ])

        summary = result.content
        messages = recent_messages

    return {
        "messages": messages,
        "summary": summary
    }


# 9. Conditional routing
def route_query(state: ChatState):

    if state["intent"] == "search":
        return "extract_search_query"

    elif state["intent"] == "followup":
        return "recommend_node"

    return "chat_node"


# 10. Build graph
workflow = StateGraph(ChatState)

workflow.add_node("router", router)
workflow.add_node("chat_node", chat_node)
workflow.add_node("extract_search_query", extract_search_query)
workflow.add_node("search_node", search_node)
workflow.add_node("recommend_node", recommend_node)
workflow.add_node("update_history", update_history)

workflow.add_edge(START, "router")

workflow.add_conditional_edges(
    "router",
    route_query,
    {
        "chat_node": "chat_node",
        "extract_search_query": "extract_search_query",
        "recommend_node": "recommend_node"
    }
)

workflow.add_edge("chat_node", "update_history")
workflow.add_edge("extract_search_query", "search_node")
workflow.add_edge("search_node", "recommend_node")
workflow.add_edge("recommend_node", "update_history")
workflow.add_edge("update_history", END)


# 11. PostgreSQL persistent memory

# Convert SQLAlchemy URL into a regular PostgreSQL URL
POSTGRES_URL = DATABASE_URL.replace(
    "postgresql+psycopg://",
    "postgresql://",
    1
)

pool = ConnectionPool(
    conninfo=POSTGRES_URL,
    min_size=1,
    max_size=10,
    kwargs={
        "autocommit": True,
        "prepare_threshold": 0
    }
)

pool.wait()

checkpointer = PostgresSaver(pool)
checkpointer.setup()

app = workflow.compile(checkpointer=checkpointer)


# 12. Chat function
def chat(user_query, thread_id="default"):

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    current_state = app.get_state(config).values or {}

    result = app.invoke(
        {
            "messages": current_state.get("messages", []),
            "user_query": user_query,
            "intent": "",
            "search_query": "",
            "places": current_state.get("places", []),
            "response": "",
            "summary": current_state.get("summary", "")
        },
        config=config
    )

    return result["response"]


# 13. Streaming chat function
def stream_chat(user_query, thread_id="default"):

    config = {
        "configurable": {
            "thread_id": thread_id
        }
    }

    current_state = app.get_state(config).values or {}

    for message, metadata in app.stream(
        {
            "messages": current_state.get("messages", []),
            "user_query": user_query,
            "intent": "",
            "search_query": "",
            "places": current_state.get("places", []),
            "response": "",
            "summary": current_state.get("summary", "")
        },
        config=config,
        stream_mode="messages"
    ):

        if metadata.get("langgraph_node") in [
            "chat_node",
            "recommend_node"
        ]:
            if message.content:
                yield message.content
