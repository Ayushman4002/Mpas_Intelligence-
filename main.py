# from graph import stream_chat

# print("Place Discovery Chatbot")
# print("Type 'exit' to quit.")

# while True:

#     user_query = input("\nYou: ")

#     if user_query.lower() == "exit":
#         break

#     print("\nBot: ", end="", flush=True)

#     for chunk in stream_chat(user_query):
#         print(chunk, end="", flush=True)

#     print()

from database import engine, Base, test_connection
import models

test_connection()

Base.metadata.create_all(bind=engine)

print("All database tables created successfully!")
