
from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

import uuid

from database import get_db, SessionLocal
from models import User, Conversation, Message
from graph import stream_chat


app = FastAPI(title="GeoNexa API")


# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://192.168.29.184:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request models
class ConversationRequest(BaseModel):
    user_id: int
    title: str = "New Chat"


class ChatRequest(BaseModel):
    message: str
    conversation_id: str
    latitude: float | None = None
    longitude: float | None = None


# Home
@app.get("/")
def home():
    return {"message": "GeoNexa API is running"}


# Chat endpoint
@app.post("/chat")
def chat_endpoint(
    request: ChatRequest,
    db: Session = Depends(get_db)
):

    conversation = db.query(Conversation).filter(
        Conversation.id == request.conversation_id
    ).first()

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    # Validate coordinates
    if (request.latitude is None) != (request.longitude is None):
        raise HTTPException(
            status_code=400,
            detail="Both latitude and longitude must be provided"
        )

    if request.latitude is not None:
        if not (-90 <= request.latitude <= 90):
            raise HTTPException(status_code=400, detail="Invalid latitude")

        if not (-180 <= request.longitude <= 180):
            raise HTTPException(status_code=400, detail="Invalid longitude")

    # Save user message
    user_message = Message(
        conversation_id=request.conversation_id,
        role="user",
        content=request.message
    )

    db.add(user_message)
    db.commit()

    def generate_response():

        full_response = ""

        try:
            for chunk in stream_chat(
                request.message,
                thread_id=request.conversation_id,
                latitude=request.latitude,
                longitude=request.longitude
            ):
                full_response += chunk
                yield chunk

        finally:
            if full_response:

                session = SessionLocal()

                try:
                    assistant_message = Message(
                        conversation_id=request.conversation_id,
                        role="assistant",
                        content=full_response
                    )

                    session.add(assistant_message)
                    session.commit()

                finally:
                    session.close()

    return StreamingResponse(
        generate_response(),
        media_type="text/plain"
    )


# Create conversation
@app.post("/conversations")
def create_conversation(
    request: ConversationRequest,
    db: Session = Depends(get_db)
):

    user = db.query(User).filter(
        User.id == request.user_id
    ).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    conversation_id = str(uuid.uuid4())

    new_conversation = Conversation(
        id=conversation_id,
        user_id=request.user_id,
        title=request.title
    )

    db.add(new_conversation)
    db.commit()

    return {
        "message": "Conversation created",
        "conversation_id": conversation_id
    }


# Get conversations
@app.get("/conversations/{user_id}")
def get_conversations(
    user_id: int,
    db: Session = Depends(get_db)
):

    conversations = db.query(Conversation).filter(
        Conversation.user_id == user_id
    ).order_by(Conversation.created_at.desc()).all()

    return [
        {
            "conversation_id": chat.id,
            "title": chat.title,
            "created_at": chat.created_at
        }
        for chat in conversations
    ]


# Get messages
@app.get("/conversations/{conversation_id}/messages")
def get_messages(
    conversation_id: str,
    db: Session = Depends(get_db)
):

    conversation = db.query(Conversation).filter(
        Conversation.id == conversation_id
    ).first()

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    messages = db.query(Message).filter(
        Message.conversation_id == conversation_id
    ).order_by(Message.created_at.asc()).all()

    return [
        {
            "role": message.role,
            "content": message.content,
            "created_at": message.created_at
        }
        for message in messages
    ]


# Register user
@app.post("/register")
def register_user(
    username: str,
    email: str,
    db: Session = Depends(get_db)
):

    new_user = User(
        username=username,
        email=email
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return {
        "message": "User registered successfully",
        "user_id": new_user.id
    }
