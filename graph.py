
from typing import TypedDict, List, Optional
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
    latitude: Optional[float]
    longitude: Optional[float]


# 3. GeoNexa system role
SYSTEM_PROMPT = """
You are GeoNexa, an AI-powered location discovery assistant.

Your responsibilities are strictly limited to:
- Finding nearby restaurants, hotels, resorts, shops and other places.
- Recommending places based on user requirements.
- Answering questions about places already recommended.
- Providing location-related assistance.

Do not answer unrelated questions about programming, science,
education, general knowledge, or other unrelated subjects.

If the user asks something outside your role, politely explain:
"I'm GeoNexa, your location discovery assistant. I can help you
find and explore places around you."

Never invent location information, ratings, reviews, prices,
distances, addresses or other place details.
"""


# 4. Router
def router(state: ChatState):

    prompt = f"""
    You are GeoNexa's intent classifier.

    Classify the latest user message into exactly one category:

    chat:
    Greetings, unrelated questions, or questions outside
    GeoNexa's location-discovery responsibilities.

    search:
    User wants to discover new places or search for places
    in a particular location.

    followup:
    User asks a question about places already fetched
    in the previous search.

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


# 5. General chat / out-of-scope response
def chat_node(state: ChatState):

    result = llm.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        SystemMessage(
            content=f"Previous conversation summary: {state['summary']}"
        ),
        *state["messages"],
        HumanMessage(content=state["user_query"])
    ])

    return {"response": result.content}


# 6. Extract place search query
def extract_search_query(state: ChatState):

    prompt = """
    You are GeoNexa's Google Places search query generator.

    Extract the user's place-search requirement.

    Return only a concise query suitable for Google Places.

    Include a location if the user explicitly mentioned one.

    If the user says "near me", do not guess or invent a city.
    The user's coordinates will be provided separately.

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


# 7. Search Google Places
def search_node(state: ChatState):

    places = search_and_format(
        state["search_query"],
        latitude=state.get("latitude"),
        longitude=state.get("longitude")
    )

    return {"places": places}


# 8. Generate recommendations
def recommend_node(state: ChatState):

    prompt = """
    You are GeoNexa, a professional local place recommendation assistant.

    Recommend places using ONLY the information provided below.

    Guidelines:
    - Give a short, helpful introduction.
    - Present recommendations in a numbered list.
    - Clearly mention the place name.
    - Include rating and review count when available.
    - Include address and contact details when available.
    - Include website links when available.
    - Do not invent reviews, prices, distances or other details.
    - If information is unavailable, say so.
    - Use clean Markdown formatting.
    - Keep the response concise and readable.
    """

    result = llm.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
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


# 9. Update conversation history
def update_history(state: ChatState):

    messages = state["messages"] + [
        HumanMessage(content=state["user_query"]),
        AIMessage(content=state["response"])
    ]

    summary = state["summary"]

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


# 10. Conditional routing
def route_query(state: ChatState):

    if state["intent"] == "search":
        return "extract_search_query"

    elif state["intent"] == "followup":
        return "recommend_node"

    return "chat_node"


# 11. Build graph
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


# 12. PostgreSQL persistent memory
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


# 13. Chat function
def chat(
    user_query,
    thread_id="default",
    latitude=None,
    longitude=None
):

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
            "summary": current_state.get("summary", ""),
            "latitude": latitude,
            "longitude": longitude
        },
        config=config
    )

    return result["response"]


# 14. Streaming chat function
def stream_chat(
    user_query,
    thread_id="default",
    latitude=None,
    longitude=None
):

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
            "summary": current_state.get("summary", ""),
            "latitude": latitude,
            "longitude": longitude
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
