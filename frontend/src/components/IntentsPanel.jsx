import { useEffect, useState } from "react";
import { api } from "../api";

export default function IntentsPanel({ onChanged }) {
  const [intents, setIntents] = useState([]);
  const [name, setName] = useState("");
  const [phrasesText, setPhrasesText] = useState("");
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const refresh = () => {
    api
      .listIntents()
      .then(setIntents)
      .catch((e) => setError(e.message));
  };

  useEffect(refresh, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError(null);
    const phrases = phrasesText
      .split("\n")
      .map((p) => p.trim())
      .filter(Boolean);
    if (!name.trim() || phrases.length === 0) {
      setError("An intent needs a name and at least one training phrase.");
      return;
    }
    setLoading(true);
    try {
      await api.createIntent(name.trim(), phrases);
      setName("");
      setPhrasesText("");
      refresh();
      onChanged?.();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const handleDelete = async (intentName) => {
    try {
      await api.deleteIntent(intentName);
      refresh();
      onChanged?.();
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <div className="panel">
      <h2>Intents</h2>
      <p className="hint">
        Each intent is a thing the user wants to do, taught by example phrases rather than hand-written rules
        &mdash; the same approach Kore.AI-style platforms use for intent models.
      </p>

      <form className="form" onSubmit={handleCreate}>
        <label>
          Intent name
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="check_request_status" />
        </label>
        <label>
          Training phrases (one per line)
          <textarea
            rows={4}
            value={phrasesText}
            onChange={(e) => setPhrasesText(e.target.value)}
            placeholder={"what's the status of my request\nwhere is my request\nhas it been approved"}
          />
        </label>
        <button type="submit" disabled={loading}>
          {loading ? "Saving..." : "Add intent"}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      <ul className="item-list">
        {intents.map((intent) => (
          <li key={intent.name}>
            <div>
              <strong>{intent.name}</strong>
              <div className="phrases">
                {intent.training_phrases.map((p, i) => (
                  <span className="chip" key={i}>
                    {p}
                  </span>
                ))}
              </div>
            </div>
            <button className="link-button" onClick={() => handleDelete(intent.name)}>
              delete
            </button>
          </li>
        ))}
        {intents.length === 0 && <li className="empty">No intents yet.</li>}
      </ul>
    </div>
  );
}
