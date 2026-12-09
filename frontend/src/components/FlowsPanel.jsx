import { useEffect, useState } from "react";
import { api } from "../api";

const STEP_TYPES = ["message", "slot_fill", "condition", "webhook", "end"];

function emptyStepFor(type) {
  switch (type) {
    case "message":
      return { type, text: "" };
    case "slot_fill":
      return { type, slot: "", entity: "", prompt: "" };
    case "condition":
      return { type, slot: "", branchesText: "" }; // branchesText: "value=stepIndex" per line
    case "webhook":
      return { type, method: "GET", url: "", save_as: "response" };
    case "end":
      return { type };
    default:
      return { type: "message", text: "" };
  }
}

function compileStep(step) {
  if (step.type === "condition") {
    const branches = {};
    step.branchesText
      .split("\n")
      .map((l) => l.trim())
      .filter(Boolean)
      .forEach((line) => {
        const [key, idx] = line.split("=").map((s) => s.trim());
        if (key !== undefined && idx !== undefined) branches[key] = Number(idx);
      });
    return { type: "condition", slot: step.slot, branches };
  }
  const { branchesText: _branchesText, ...rest } = step;
  return rest;
}

export default function FlowsPanel({ intents }) {
  const [flows, setFlows] = useState([]);
  const [name, setName] = useState("");
  const [triggerIntent, setTriggerIntent] = useState("");
  const [steps, setSteps] = useState([]);
  const [draftType, setDraftType] = useState("message");
  const [draft, setDraft] = useState(emptyStepFor("message"));
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  const refresh = () => {
    api
      .listFlows()
      .then(setFlows)
      .catch((e) => setError(e.message));
  };

  useEffect(refresh, []);

  const addStep = () => {
    setSteps((s) => [...s, draft]);
    setDraft(emptyStepFor(draftType));
  };

  const removeStep = (index) => setSteps((s) => s.filter((_, i) => i !== index));
  const moveStep = (index, dir) =>
    setSteps((s) => {
      const copy = [...s];
      const target = index + dir;
      if (target < 0 || target >= copy.length) return copy;
      [copy[index], copy[target]] = [copy[target], copy[index]];
      return copy;
    });

  const handleCreateFlow = async (e) => {
    e.preventDefault();
    setError(null);
    if (!name.trim() || !triggerIntent || steps.length === 0) {
      setError("A flow needs a name, a trigger intent, and at least one step.");
      return;
    }
    setLoading(true);
    try {
      await api.createFlow(name.trim(), triggerIntent, steps.map(compileStep));
      setName("");
      setTriggerIntent("");
      setSteps([]);
      refresh();
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="panel">
      <h2>Dialog Flows</h2>
      <p className="hint">
        A flow is an ordered list of steps that runs once its trigger intent matches. Step indices in a{" "}
        <code>condition</code> step refer to this flow's own step list (0-based) once saved.
      </p>

      <form className="form" onSubmit={handleCreateFlow}>
        <label>
          Flow name
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="check_request_status_flow" />
        </label>
        <label>
          Trigger intent
          <select value={triggerIntent} onChange={(e) => setTriggerIntent(e.target.value)}>
            <option value="">-- choose an intent --</option>
            {intents.map((i) => (
              <option key={i.name} value={i.name}>
                {i.name}
              </option>
            ))}
          </select>
        </label>

        <div className="step-builder">
          <h3>Steps</h3>
          <ol className="step-list">
            {steps.map((s, i) => (
              <li key={i}>
                <span className="step-type">{s.type}</span>
                <span className="step-summary">{summarizeStep(s)}</span>
                <span className="step-actions">
                  <button type="button" onClick={() => moveStep(i, -1)}>
                    &uarr;
                  </button>
                  <button type="button" onClick={() => moveStep(i, 1)}>
                    &darr;
                  </button>
                  <button type="button" onClick={() => removeStep(i)}>
                    remove
                  </button>
                </span>
              </li>
            ))}
            {steps.length === 0 && <li className="empty">No steps added yet.</li>}
          </ol>

          <div className="step-draft">
            <select
              value={draftType}
              onChange={(e) => {
                setDraftType(e.target.value);
                setDraft(emptyStepFor(e.target.value));
              }}
            >
              {STEP_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
            <StepFields draft={draft} setDraft={setDraft} />
            <button type="button" onClick={addStep}>
              + add step
            </button>
          </div>
        </div>

        <button type="submit" disabled={loading}>
          {loading ? "Saving..." : "Save flow"}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      <ul className="item-list">
        {flows.map((flow) => (
          <li key={flow.name}>
            <strong>{flow.name}</strong> <span className="hint">triggers on &ldquo;{flow.trigger_intent}&rdquo;</span>
            <ol className="step-list readonly">
              {flow.definition.map((s, i) => (
                <li key={i}>
                  <span className="step-type">
                    {i}: {s.type}
                  </span>
                  <span className="step-summary">{summarizeStep(s)}</span>
                </li>
              ))}
            </ol>
          </li>
        ))}
        {flows.length === 0 && <li className="empty">No flows yet.</li>}
      </ul>
    </div>
  );
}

function summarizeStep(s) {
  switch (s.type) {
    case "message":
      return s.text;
    case "slot_fill":
      return `fill "${s.slot}" from entity "${s.entity}" -- "${s.prompt}"`;
    case "condition":
      return s.branches
        ? `on "${s.slot}": ${Object.entries(s.branches)
            .map(([k, v]) => `${k}->${v}`)
            .join(", ")}`
        : `on "${s.slot}"`;
    case "webhook":
      return `${s.method} ${s.url} -> slots.${s.save_as}`;
    case "end":
      return "(ends conversation)";
    default:
      return "";
  }
}

function StepFields({ draft, setDraft }) {
  const update = (key) => (e) => setDraft({ ...draft, [key]: e.target.value });

  if (draft.type === "message") {
    return <input placeholder="Message text (use {{slot}} to interpolate)" value={draft.text} onChange={update("text")} />;
  }
  if (draft.type === "slot_fill") {
    return (
      <>
        <input placeholder="slot name" value={draft.slot} onChange={update("slot")} />
        <input placeholder="entity to extract" value={draft.entity} onChange={update("entity")} />
        <input placeholder="prompt to ask the user" value={draft.prompt} onChange={update("prompt")} />
      </>
    );
  }
  if (draft.type === "condition") {
    return (
      <>
        <input placeholder="slot to branch on" value={draft.slot} onChange={update("slot")} />
        <textarea
          placeholder={"one branch per line, e.g.\ntrue=3\ndefault=5"}
          rows={2}
          value={draft.branchesText}
          onChange={update("branchesText")}
        />
      </>
    );
  }
  if (draft.type === "webhook") {
    return (
      <>
        <select value={draft.method} onChange={update("method")}>
          <option>GET</option>
          <option>POST</option>
        </select>
        <input placeholder="https://.../{{slot}}" value={draft.url} onChange={update("url")} />
        <input placeholder="save result into slot" value={draft.save_as} onChange={update("save_as")} />
      </>
    );
  }
  return null;
}
