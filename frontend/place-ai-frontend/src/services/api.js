
const API_BASE = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

export const USER_ID = Number(import.meta.env.VITE_USER_ID || 1);

async function check(response) {
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;

    try {
      const body = await response.json();
      detail = body.detail || detail;
    } catch {}

    throw new Error(detail);
  }

  return response;
}

export async function getConversations(userId = USER_ID) {
  const response = await check(
    await fetch(`${API_BASE}/conversations/${userId}`)
  );

  return response.json();
}

export async function getMessages(conversationId) {
  const response = await check(
    await fetch(`${API_BASE}/conversations/${conversationId}/messages`)
  );

  return response.json();
}

export async function createConversation(title = "New Chat", userId = USER_ID) {
  const response = await check(
    await fetch(`${API_BASE}/conversations`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: userId, title })
    })
  );

  return response.json();
}

export async function sendMessage(
  conversationId,
  message,
  latitude,
  longitude,
  onChunk
) {
  const response = await check(
    await fetch(`${API_BASE}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        conversation_id: conversationId,
        message,
        latitude: latitude ?? null,
        longitude: longitude ?? null
      })
    })
  );

  if (!response.body) {
    const text = await response.text();
    onChunk(text);
    return text;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let fullText = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    const chunk = decoder.decode(value, { stream: true });
    fullText += chunk;
    onChunk(chunk);
  }

  const finalChunk = decoder.decode();

  if (finalChunk) {
    fullText += finalChunk;
    onChunk(finalChunk);
  }

  return fullText;
}
