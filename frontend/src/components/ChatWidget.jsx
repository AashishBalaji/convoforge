import { useRef, useState, useEffect } from "react";
import { api } from "../api";

export default function ChatWidget() {
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([
    { from: "bot", text: "Say hi, or ask about a request's status, to get started." },
  ]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState(null);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const send = async (e) => {
    e.preventDefault();
    const text = input.trim();
    if (!text || sending) return;
    setMessages((m) => [...m, { from: "user", text }]);
    setInput("");
    setSending(true);
    setError(null);
    try {
      const result = await api.sendMessage(sessionId, text);
      setSessionId(result.session_id);
      setMessages((m) => [
        ...m,
        ...result.responses.map((r) => ({ from: "bot", text: r })),
        ...(result.matched_intent
          ? [{ from: "meta", text: `matched intent: ${result.matched_intent} (${(result.confidence * 100).toFixed(0)}%)` }]
          : []),
      ]);
    } catch (e) {
      setError(e.message);
    } finally {
      setSending(false);
    }
  };

  const resetConversation = () => {
    setSessionId(null);
    setMessages([{ from: "bot", text: "New conversation started. Say hi, or ask about a request's status." }]);
    setError(null);
  };

  return (
    <div className="panel chat-panel">
      <div className="chat-header">
        <h2>Test the bot</h2>
        <button className="link-button" onClick={resetConversation}>
          new conversation
        </button>
      </div>

      <div className="chat-window">
        {messages.map((m, i) => (
          <div key={i} className={`bubble ${m.from}`}>
            {m.text}
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {error && <p className="error">{error}</p>}

      <form className="chat-input" onSubmit={send}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type a message..."
          disabled={sending}
        />
        <button type="submit" disabled={sending}>
          {sending ? "..." : "Send"}
        </button>
      </form>
    </div>
  );
}
