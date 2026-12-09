const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      // ignore: body wasn't JSON
    }
    throw new Error(`${res.status} ${detail}`);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  listIntents: () => request("/intents"),
  createIntent: (name, training_phrases) =>
    request("/intents", { method: "POST", body: JSON.stringify({ name, training_phrases }) }),
  deleteIntent: (name) => request(`/intents/${encodeURIComponent(name)}`, { method: "DELETE" }),

  listEntities: () => request("/entities"),
  createEntity: (name, pattern) =>
    request("/entities", { method: "POST", body: JSON.stringify({ name, pattern }) }),

  listFlows: () => request("/flows"),
  createFlow: (name, trigger_intent, definition) =>
    request("/flows", { method: "POST", body: JSON.stringify({ name, trigger_intent, definition }) }),

  sendMessage: (session_id, text) =>
    request("/conversation/message", { method: "POST", body: JSON.stringify({ session_id, text }) }),
};
