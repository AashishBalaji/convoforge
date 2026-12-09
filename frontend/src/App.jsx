import { useEffect, useState } from "react";
import "./index.css";
import { api } from "./api";
import IntentsPanel from "./components/IntentsPanel";
import EntitiesPanel from "./components/EntitiesPanel";
import FlowsPanel from "./components/FlowsPanel";
import ChatWidget from "./components/ChatWidget";

function App() {
  const [tab, setTab] = useState("builder");
  const [intents, setIntents] = useState([]);

  const refreshIntents = () => {
    api.listIntents().then(setIntents).catch(() => {});
  };

  useEffect(refreshIntents, []);

  return (
    <div className="app">
      <header className="app-header">
        <h1>ConvoForge</h1>
        <p>A small conversational-AI platform: define intents, entities and dialog flows, then test the bot live.</p>
        <nav className="tabs">
          <button className={tab === "builder" ? "active" : ""} onClick={() => setTab("builder")}>
            Builder
          </button>
          <button className={tab === "chat" ? "active" : ""} onClick={() => setTab("chat")}>
            Chat
          </button>
        </nav>
      </header>

      {tab === "builder" ? (
        <main className="builder-grid">
          <IntentsPanel onChanged={refreshIntents} />
          <EntitiesPanel />
          <FlowsPanel intents={intents} />
        </main>
      ) : (
        <main className="chat-grid">
          <ChatWidget />
        </main>
      )}
    </div>
  );
}

export default App;
