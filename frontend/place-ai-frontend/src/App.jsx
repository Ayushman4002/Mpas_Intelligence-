
import { useEffect, useRef, useState } from "react";
import {
  Globe2,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  Send,
  MapPin,
  MessageCircle,
  LoaderCircle,
  Sparkles
} from "lucide-react";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import EarthScene from "./components/EarthScene";
import {
  createConversation,
  getConversations,
  getMessages,
  sendMessage
} from "./services/api";

function formatTime(value) {
  if (!value) return "";

  return new Date(value).toLocaleDateString([], {
    month: "short",
    day: "numeric"
  });
}

function needsLocation(query) {
  return /\b(near me|nearby|around me|closest to me|close to me|in my area|near my location|around my location)\b/i.test(query);
}

function getBrowserLocation() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("Your browser does not support location detection. Please enter a city name."));
      return;
    }

    navigator.geolocation.getCurrentPosition(
      (position) => {
        resolve({
          latitude: position.coords.latitude,
          longitude: position.coords.longitude
        });
      },
      (error) => {
        let message = "Unable to access your location. Please enter a city name.";

        if (error.code === error.PERMISSION_DENIED) {
          message = "Location permission was denied. Please allow location access or enter a city name.";
        } else if (error.code === error.TIMEOUT) {
          message = "Location request timed out. Please try again or enter a city name.";
        }

        reject(new Error(message));
      },
      {
        enableHighAccuracy: true,
        timeout: 10000,
        maximumAge: 60000
      }
    );
  });
}

function MarkdownMessage({ content }) {
  return (
    <div className="message-markdown">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          a: ({ node, ...props }) => (
            <a
              {...props}
              target="_blank"
              rel="noopener noreferrer"
            />
          )
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}

export default function App() {
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [conversations, setConversations] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  async function refreshConversations() {
    const chats = await getConversations();
    setConversations(chats);
  }

  useEffect(() => {
    refreshConversations().catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function startNewChat() {
    setError("");
    setActiveId(null);
    setMessages([]);
    inputRef.current?.focus();
  }

  async function openConversation(id) {
    setError("");
    setActiveId(id);
    setMessages([]);

    try {
      const history = await getMessages(id);

      setMessages(
        history.map((item) => ({
          role: item.role,
          content: item.content
        }))
      );
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSend(event) {
    event?.preventDefault();

    const text = input.trim();

    if (!text || loading) return;

    setError("");
    setLoading(true);

    try {
      // Detect whether this query needs the user's current location.
      let location = {
        latitude: null,
        longitude: null
      };

      if (needsLocation(text)) {
        try {
          location = await getBrowserLocation();
        } catch (locationError) {
          setError(locationError.message);
          setLoading(false);
          return;
        }
      }

      setInput("");

      let conversationId = activeId;

      if (!conversationId) {
        const created = await createConversation(
          text.slice(0, 42) || "New Chat"
        );

        conversationId = created.conversation_id;
        setActiveId(conversationId);

        await refreshConversations();
      }

      setMessages((prev) => [
        ...prev,
        { role: "user", content: text },
        { role: "assistant", content: "" }
      ]);

      await sendMessage(
        conversationId,
        text,
        location.latitude,
        location.longitude,
        (chunk) => {
          setMessages((prev) => {
            const updated = [...prev];
            const last = updated[updated.length - 1];

            if (last?.role === "assistant") {
              updated[updated.length - 1] = {
                ...last,
                content: last.content + chunk
              };
            }

            return updated;
          });
        }
      );

      await refreshConversations();
    } catch (err) {
      setError(err.message);

      setMessages((prev) => {
        const updated = [...prev];

        if (
          updated[updated.length - 1]?.role === "assistant" &&
          !updated[updated.length - 1].content
        ) {
          updated.pop();
        }

        return updated;
      });
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  }

  const hasMessages = messages.length > 0;

  return (
    <main className="app-shell">
      <EarthScene />

      <div className="ambient-vignette" />

      <div className="app-layout">

        {/* Sidebar */}
        <aside
          className={`sidebar ${
            sidebarOpen ? "sidebar-open" : "sidebar-closed"
          }`}
        >
          <div className="brand">
            <div className="brand-mark">
              <Globe2 size={19} />
            </div>

            {sidebarOpen && (
              <span>
                GEO<span className="brand-accent">NEXA</span>
              </span>
            )}
          </div>

          {sidebarOpen && (
            <>
              <button
                className="new-chat-button"
                onClick={startNewChat}
              >
                <Plus size={17} />
                New chat
              </button>

              <div className="history-label">
                YOUR CONVERSATIONS
              </div>

              <div className="conversation-list">
                {conversations.map((chat) => (
                  <button
                    key={chat.conversation_id}
                    className={`conversation-item ${
                      activeId === chat.conversation_id ? "active" : ""
                    }`}
                    onClick={() =>
                      openConversation(chat.conversation_id)
                    }
                  >
                    <MessageCircle size={15} />

                    <span>
                      {chat.title || "New Chat"}
                    </span>

                    <small>
                      {formatTime(chat.created_at)}
                    </small>
                  </button>
                ))}

                {conversations.length === 0 && (
                  <p className="empty-history">
                    Your conversations will appear here.
                  </p>
                )}
              </div>

              <div className="sidebar-footer">
                <span className="status-dot" />
                GEOLOCATION AI
                <span className="version">V1.0</span>
              </div>
            </>
          )}
        </aside>

        {/* Main panel */}
        <section className="main-panel">

          <header className="topbar">
            <button
              className="icon-button"
              onClick={() => setSidebarOpen((value) => !value)}
              aria-label="Toggle sidebar"
            >
              {sidebarOpen ? (
                <PanelLeftClose size={19} />
              ) : (
                <PanelLeftOpen size={19} />
              )}
            </button>

            <div className="topbar-center">
              <span className="online-dot" />
              GEONEXA LOCATION ASSISTANT
            </div>

            <div className="topbar-right">
              <span className="topbar-pill">
                <Sparkles size={13} />
                AI POWERED
              </span>
            </div>
          </header>

          {/* Chat area */}
          <div
            className={`chat-area ${
              hasMessages ? "chat-area-active" : ""
            }`}
          >
            {!hasMessages ? (
              <div className="welcome">
                <div className="welcome-icon">
                  <MapPin size={22} />
                </div>

                <p className="eyebrow">
                  YOUR WORLD, DISCOVERED
                </p>

                <h1>
                  Where would you
                  <br />
                  <span>like to explore?</span>
                </h1>

                <p className="welcome-copy">
                  Discover remarkable places, find local favourites,
                  and plan your next experience through conversation.
                </p>

                <div className="suggestions">
                  {[
                    "Best cafés nearby",
                    "Top places to visit in Dehradun",
                    "Find great shoe stores"
                  ].map((suggestion) => (
                    <button
                      key={suggestion}
                      onClick={() => {
                        setInput(suggestion);
                        inputRef.current?.focus();
                      }}
                    >
                      {suggestion}
                      <span>↗</span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              <div className="messages">
                {messages.map((message, index) => (
                  <div
                    key={index}
                    className={`message-row ${message.role}`}
                  >
                    {message.role === "assistant" && (
                      <div className="assistant-avatar">
                        <Globe2 size={15} />
                      </div>
                    )}

                    <div
                      className={`message-bubble ${message.role}`}
                    >
                      {message.role === "assistant" ? (
                        message.content ? (
                          <MarkdownMessage content={message.content} />
                        ) : (
                          loading &&
                          index === messages.length - 1 && (
                            <span className="typing">
                              <i />
                              <i />
                              <i />
                            </span>
                          )
                        )
                      ) : (
                        message.content
                      )}
                    </div>
                  </div>
                ))}

                <div ref={bottomRef} />
              </div>
            )}
          </div>

          {error && (
            <div className="error-banner">
              {error}
            </div>
          )}

          {/* Message composer */}
          <form
            className="composer-wrap"
            onSubmit={handleSend}
          >
            <div className="composer">
              <textarea
                ref={inputRef}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    handleSend();
                  }
                }}
                placeholder="Ask about places, experiences, or destinations..."
                rows={1}
              />

              <button
                className="send-button"
                type="submit"
                disabled={!input.trim() || loading}
                aria-label="Send message"
              >
                {loading ? (
                  <LoaderCircle size={18} className="spin" />
                ) : (
                  <Send size={17} />
                )}
              </button>
            </div>

            <p className="composer-note">
              GeoNexa can make mistakes. Verify important details before visiting.
            </p>
          </form>

        </section>
      </div>
    </main>
  );
}
