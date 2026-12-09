import { useEffect, useState } from "react";
import { api } from "../api";

const BUILT_IN_NAMES = ["email", "phone_number", "order_id", "request_id", "date", "number"];

export default function EntitiesPanel() {
  const [entities, setEntities] = useState([]);
  const [name, setName] = useState("");
  const [pattern, setPattern] = useState("");
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const refresh = () => {
    api
      .listEntities()
      .then(setEntities)
      .catch((e) => setError(e.message));
  };

  useEffect(refresh, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setError(null);
    if (!name.trim() || !pattern.trim()) {
      setError("An entity needs a name and a pattern.");
      return;
    }
    try {
      new RegExp(pattern);
    } catch {
      setError("That's not a valid regular expression.");
      return;
    }
    setLoading(true);
    try {
      await api.createEntity(name.trim(), pattern.trim());
      setName("");
      setPattern("");
      refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="panel">
      <h2>Entities</h2>
      <p className="hint">
        Entities are the pieces of information picked out of a message (an ID, an amount, an email). Built-ins
        ({BUILT_IN_NAMES.join(", ")}) are always available; add custom ones below.
      </p>

      <form className="form" onSubmit={handleCreate}>
        <label>
          Entity name
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="priority" />
        </label>
        <label>
          Regex pattern
          <input
            value={pattern}
            onChange={(e) => setPattern(e.target.value)}
            placeholder="\\b(low|medium|high)\\b"
          />
        </label>
        <button type="submit" disabled={loading}>
          {loading ? "Saving..." : "Add entity"}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      <ul className="item-list">
        {entities.map((entity) => (
          <li key={entity.name}>
            <strong>{entity.name}</strong>
            <code>{entity.pattern}</code>
          </li>
        ))}
        {entities.length === 0 && <li className="empty">No custom entities yet.</li>}
      </ul>
    </div>
  );
}
