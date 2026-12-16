import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Link,
  Route,
  Routes,
  useNavigate,
  useParams,
} from "react-router-dom";
import "./styles.css";
import { API_BASE_URL } from "./config";
const labels = {
  active: "Active",
  closed: "Closed",
  archived: "Archived",
  overdue: "Overdue",
  due_today: "Due today",
  upcoming: "Upcoming",
  complete: "Complete",
  high: "High",
  medium: "Medium",
  low: "Low",
  source: "Source fact",
  suggestion: "Suggestion",
  uncertain: "Unresolved",
};
async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, options);
  } catch {
    throw new Error("Karya could not reach the backend. Check that FastAPI is running.");
  }
  if (!response.ok) {
    const contentType = response.headers.get("content-type") || "";
    const data = contentType.includes("application/json")
      ? await response.json().catch(() => ({}))
      : {};
    throw new Error(data.detail || `The request failed (${response.status}).`);
  }
  return response.status === 204 ? null : response.json();
}
const Status = ({ value }) => (
  <span className={`status ${value}`}>{labels[value] || value}</span>
);
function Layout({ children }) {
  return (
    <>
      <header>
        <Link className="brand" to="/">
          KARYA <small>ACTION DESK</small>
        </Link>
        <nav>
          <Link to="/">Dashboard</Link>
          <Link to="/archive">Archive</Link>
        </nav>
      </header>
      <main>{children}</main>
      <footer>
        Karya is an informational action-planning tool, not a lawyer, authority,
        advisor, or source of guaranteed outcomes. Verify important details with
        the relevant organization.
      </footer>
    </>
  );
}
function Dashboard() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api("/api/dashboard")
      .then(setData)
      .catch((e) => setError(e.message));
  }, []);
  if (error) return <p className="error">{error}</p>;
  if (!data) return <p className="loading">Loading your desk...</p>;
  const d = data.dashboard;
  return (
    <>
      <div className="hero">
        <div>
          <p className="eyebrow">YOUR ADMINISTRATIVE WORKSPACE</p>
          <h1>Make the next step clear.</h1>
          <p className="lede">
            Keep supplied information, deadlines, actions, and drafts together
            without pretending to know what has not been confirmed.
          </p>
        </div>
        <Link className="button primary" to="/new">
          Create case <span>+</span>
        </Link>
      </div>
      <section className="grid">
        <Group
          title="Active cases"
          action={<Link to="/new">+ New case</Link>}
          items={d.active_cases}
          empty="No active cases yet. Create a case to begin."
          render={(c) => (
            <Link className="card row" to={`/cases/${c.id}`}>
              <div>
                <strong>{c.title}</strong>
                <small>
                  {c.input_mode === "pasted_document_text"
                    ? "Pasted document"
                    : "Situation description"}
                </small>
              </div>
              <Status value={c.lifecycle_state} />
            </Link>
          )}
        />
        <Group
          title="Next 7 days"
          items={d.upcoming_deadlines}
          empty="No incomplete deadlines due soon."
          render={(x) => (
            <Link className="card row" to={`/cases/${x.case_id}`}>
              <div>
                <strong>{x.label}</strong>
                <small>
                  {x.case_title} · {x.due_on}
                </small>
              </div>
              <Status value={x.derived_state} />
            </Link>
          )}
        />
        <Group
          title="Incomplete actions"
          items={d.incomplete_actions}
          empty="Your checklist is clear."
          render={(x) => (
            <Link className="card row" to={`/cases/${x.case_id}`}>
              <div>
                <strong>{x.description}</strong>
                <small>{x.case_title}</small>
              </div>
              <Status value={x.priority} />
            </Link>
          )}
        />
        <Group
          title="Recently updated"
          items={d.recent_cases}
          empty="No recent cases."
          render={(c) => (
            <Link className="card row" to={`/cases/${c.id}`}>
              <div>
                <strong>{c.title}</strong>
                <small>
                  Updated {new Date(c.updated_at).toLocaleDateString()}
                </small>
              </div>
              <Status value={c.lifecycle_state} />
            </Link>
          )}
        />
      </section>
    </>
  );
}
function Group({ title, action, items, empty, render }) {
  return (
    <section className="group">
      <div className="section-heading">
        <h2>{title}</h2>
        {action}
      </div>
      {items.length ? (
        items.map((x, i) => (
          <React.Fragment key={x.id || `${x.case_id}-${i}`}>
            {render(x)}
          </React.Fragment>
        ))
      ) : (
        <div className="empty">{empty}</div>
      )}
    </section>
  );
}
function NewCase() {
  const nav = useNavigate();
  const [form, setForm] = useState({
    title: "",
    input_mode: "pasted_document_text",
    source_text: "",
  });
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");
  const submit = async (e) => {
    e.preventDefault();
    if (!form.title.trim() || !form.source_text.trim())
      return setError("A title and source text are required.");
    const body = new FormData();
    Object.entries(form).forEach(([k, v]) => body.append(k, v));
    if (file) body.append("attachment", file);
    try {
      const result = await api("/api/cases", { method: "POST", body });
      nav(`/cases/${result.case.id}`);
    } catch (err) {
      setError(err.message);
    }
  };
  return (
    <FormShell
      title="Start a new case"
      intro="Capture the source first. Karya will keep it as the authoritative record for this workspace."
    >
      <form onSubmit={submit} className="form">
        {error && <div className="error">{error}</div>}
        <label>
          Case title
          <input
            value={form.title}
            maxLength="120"
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            placeholder="e.g. Scholarship decision response"
          />
          <small>1–120 characters</small>
        </label>
        <label>
          What are you working from?
          <select
            value={form.input_mode}
            onChange={(e) => setForm({ ...form, input_mode: e.target.value })}
          >
            <option value="pasted_document_text">Pasted document text</option>
            <option value="situation_description">Describe a situation</option>
          </select>
        </label>
        <label>
          Source text
          <textarea
            value={form.source_text}
            maxLength="10000"
            onChange={(e) => setForm({ ...form, source_text: e.target.value })}
            placeholder="Paste the notice, letter, or your own description here..."
          />
          <small>{form.source_text.length}/10,000 characters</small>
        </label>
        <label>
          Optional reference attachment
          <input type="file" onChange={(e) => setFile(e.target.files[0])} />
          <small>Reference only. Contents are not analyzed.</small>
        </label>
        <div className="actions">
          <Link className="button" to="/">
            Cancel
          </Link>
          <button className="button primary">Create Action Desk</button>
        </div>
      </form>
    </FormShell>
  );
}
function FormShell({ title, intro, children }) {
  return (
    <div className="narrow">
      <Link className="back" to="/">
        ← Dashboard
      </Link>
      <p className="eyebrow">NEW WORKSPACE</p>
      <h1>{title}</h1>
      <p className="lede">{intro}</p>
      {children}
    </div>
  );
}
function CaseDeskRoute() {
  const { id } = useParams();
  return <CaseDesk key={id} id={id} />;
}

function CaseDesk({ id }) {
  const nav = useNavigate();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  const load = () => setRevision((value) => value + 1);
  useEffect(() => {
    let active = true;
    api(`/api/cases/${id}`)
      .then((result) => {
        if (active) setData(result.case);
      })
      .catch((err) => {
        if (active) setError(err.message);
      });
    return () => { active = false; };
  }, [id, revision]);
  if (error) return <p className="error">{error}</p>;
  if (!data) return <p className="loading">Loading case...</p>;
  const mutate = async (path, options) => {
    try {
      await api(path, options);
      load();
    } catch (e) {
      setError(e.message);
    }
  };
  const addDeadline = async (e) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    await mutate(`/api/cases/${id}/deadlines`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ label: f.get("label"), due_on: f.get("due_on") }),
    });
    e.currentTarget.reset();
  };
  const addAction = async (e) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    await mutate(`/api/cases/${id}/actions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        description: f.get("description"),
        priority: f.get("priority"),
      }),
    });
    e.currentTarget.reset();
  };
  return (
    <>
      <div className="case-top">
        <div>
          <Link className="back" to="/">
            ← Dashboard
          </Link>
          <p className="eyebrow">ACTION DESK</p>
          <h1>{data.title}</h1>
          <Status value={data.lifecycle_state} />
        </div>
        <div className="actions">
          {data.lifecycle_state !== "archived" && (
            <button
              className="button"
              onClick={() =>
                mutate(`/api/cases/${id}/lifecycle`, {
                  method: "PATCH",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({
                    target_state:
                      data.lifecycle_state === "active" ? "closed" : "active",
                  }),
                })
              }
            >
              {data.lifecycle_state === "active" ? "Close case" : "Reopen case"}
            </button>
          )}
          {data.lifecycle_state !== "archived" && (
            <button
              className="button danger"
              onClick={() =>
                window.confirm("Archive this case?") &&
                mutate(`/api/cases/${id}/lifecycle`, {
                  method: "PATCH",
                  headers: { "Content-Type": "application/json" },
                  body: JSON.stringify({
                    target_state: "archived",
                    confirm: true,
                  }),
                })
              }
            >
              {"Archive case"}
            </button>
          )}
          {data.lifecycle_state === "archived" && (
            <button
              className="button primary"
              onClick={() =>
                mutate(`/api/cases/${id}/restore`, { method: "POST" })
              }
            >
              Restore case
            </button>
          )}
        </div>
      </div>
      {data.is_plan_review_needed && (
        <div className="notice">
          <strong>Plan needs review.</strong> The source changed. Check each
          plan item against the updated information.
          <button
            onClick={() =>
              mutate(`/api/cases/${id}/dismiss-plan-review`, { method: "POST" })
            }
          >
            Dismiss
          </button>
        </div>
      )}
      <div className="desk-grid">
        <section className="panel source">
          <div className="section-heading">
            <h2>Source record</h2>
            <span className="muted">
              {data.input_mode === "pasted_document_text"
                ? "Pasted document text"
                : "Situation description"}
            </span>
          </div>
          <pre>{data.source_text}</pre>
          {data.attachment && (
            <div className="attachment">
              📎 {data.attachment.original_file_name} · reference material only
            </div>
          )}
        </section>
        <ActionBrief data={data} />
        <section className="panel" id="understanding">
          <h2>Understanding</h2>
          {data.sections.map((s) => (
            <div className="understanding" key={s.section_name}>
              <div>
                <strong>{s.label || s.section_name.replace(/_/g, " ")}</strong>
                <Status value={s.evidence_type === "source_grounded" ? "source" : s.evidence_type === "suggestion" ? "suggestion" : "uncertain"} />
              </div>
              <p className={`evidence-${s.evidence_type || "unresolved"}`}>{s.content}</p>
                <small>{s.evidence_type === "source_grounded" ? "Directly supported by the source record." : s.evidence_type === "suggestion" ? "Suggested action, not a fact stated by the source." : s.uncertainty_explanation}</small>
                {s.evidence_type === "source_grounded" && s.source_evidence && <details className="evidence-details"><summary>View source evidence</summary><blockquote>{s.source_evidence}</blockquote></details>}
            </div>
          ))}
        </section>
        <section className="panel" id="timeline">
          <div className="section-heading">
            <h2>Timeline</h2>
            <span className="muted">{data.deadlines.length} deadlines</span>
          </div>
          {data.deadlines.length ? (
            data.deadlines.map((d) => (
              <div className="card row" key={d.id}>
                <div>
                  <strong>{d.label}</strong>
                  <small>{d.display_date || d.due_on || "Exact due date cannot be determined from the supplied information."}</small>
                  {d.source_evidence && <small className="deadline-evidence">Source: {d.source_evidence}</small>}
                  {d.source_evidence && <details className="evidence-details"><summary>View source evidence</summary><blockquote>{d.source_evidence}</blockquote></details>}
                </div>
                <div className="actions">
                  <Status value={d.derived_state} />
                  {data.lifecycle_state !== "archived" && (
                    <button
                      className="icon"
                      onClick={() =>
                        mutate(`/api/deadlines/${d.id}`, {
                          method: "PATCH",
                          headers: { "Content-Type": "application/json" },
                          body: JSON.stringify({
                            completion_state:
                              d.completion_state === "complete"
                                ? "incomplete"
                                : "complete",
                          }),
                        })
                      }
                    >
                      ✓
                    </button>
                  )}
                </div>
              </div>
            ))
          ) : (
            <div className="empty">No deadlines yet. Add one below.</div>
          )}
          {data.lifecycle_state !== "archived" && (
            <form className="inline-form" onSubmit={addDeadline}>
              <input name="label" required placeholder="Deadline label" />
              <input name="due_on" required type="date" />
              <button className="button primary">Add</button>
            </form>
          )}
        </section>
        <section className="panel" id="checklist">
          <div className="section-heading">
            <h2>Checklist</h2>
            <span className="progress">{data.action_progress.display}</span>
          </div>
          {data.actions.map((a) => (
            <div className="card row" key={a.id}>
              <div className={a.is_completed ? "done" : ""}>
                <strong>{a.description}</strong>
                <small>
                  <Status value={a.priority} />
                  <Status value={a.evidence_type === "source_suggestion" ? "suggestion" : "user"} />
                  {a.source_evidence && <details className="evidence-details"><summary>View source evidence</summary><blockquote>{a.source_evidence}</blockquote></details>}
                </small>
              </div>
              {data.lifecycle_state !== "archived" && (
                <button
                  className="icon"
                  onClick={() =>
                    mutate(`/api/actions/${a.id}`, {
                      method: "PATCH",
                      headers: { "Content-Type": "application/json" },
                      body: JSON.stringify({ is_completed: !a.is_completed }),
                    })
                  }
                >
                  {a.is_completed ? "↶" : "✓"}
                </button>
              )}
            </div>
          ))}
          {data.lifecycle_state !== "archived" && (
            <form className="inline-form" onSubmit={addAction}>
              <input name="description" required placeholder="Add an action" />
              <select name="priority" defaultValue="medium">
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
              <button className="button primary">Add</button>
            </form>
          )}
        </section>
        <Drafts data={data} reload={load} setError={setError} />
      </div>
    </>
  );
}
function ActionBrief({ data }) {
  const situation = data.sections.find((s) => s.section_name === "plain_language_explanation");
  const question = data.sections.find((s) => s.section_name === "questions_to_ask");
  const nextDeadline = data.deadlines.find((d) => d.completion_state === "incomplete");
  const nextAction = data.actions.find((a) => !a.is_completed);
  const draft = data.drafts?.[data.drafts.length - 1];
  const doNext = nextDeadline || nextAction;
  const doNextProvenance = nextDeadline?.source_evidence ? "source" : nextAction?.evidence_type === "source_suggestion" ? "suggestion" : "user";
  return (
    <section className={`action-brief ${data.lifecycle_state}`}>
      <div className="action-brief-heading">
        <div><p className="eyebrow">ACTION BRIEF</p><h2>{data.lifecycle_state === "closed" ? "Case closed" : data.lifecycle_state === "archived" ? "Archived brief" : "Your next move"}</h2></div>
        <Status value={data.lifecycle_state} />
      </div>
      <div className="action-brief-grid">
        <BriefItem label="Situation" href="#understanding" provenance={situation?.evidence_type === "source_grounded" ? "source" : "uncertain"}>
          {situation?.content || "No source-grounded situation is available."}
        </BriefItem>
        <BriefItem label="Do next" href={doNext ? (nextDeadline ? "#timeline" : "#checklist") : "#checklist"} provenance={doNextProvenance}>
          {doNext ? <><strong>{doNext.label || doNext.description}</strong>{nextDeadline && <small>{nextDeadline.display_date || `Due ${nextDeadline.due_on}`}</small>}</> : "No incomplete action or deadline."}
        </BriefItem>
        <BriefItem label="Still to confirm" href="#understanding" provenance="uncertain">
          {question?.content || "No unresolved question is recorded."}
        </BriefItem>
        <BriefItem label="Ready to prepare" href="#drafts" provenance="suggestion">
          {draft ? `Prepare a ${draft.draft_type.replace(/_/g, " ")} to ${draft.recipient_details || "[Organization name]"}` : "Prepare a reply to [Organization name]"}
        </BriefItem>
      </div>
    </section>
  );
}
function BriefItem({ label, href, provenance, children }) {
  return <a className="brief-item" href={href}><div className="brief-label"><span>{label}</span><Status value={provenance} /></div><div className="brief-value">{children}</div><small>View details</small></a>;
}
function Drafts({ data, reload, setError }) {
  const [type, setType] = useState("reply");
  const [purpose, setPurpose] = useState("");
  const [draft, setDraft] = useState(null);
  useEffect(() => {
    setDraft(data.drafts?.length ? data.drafts[data.drafts.length - 1] : null);
  }, [data.drafts]);
  const generate = async () => {
    try {
      const r = await api(`/api/cases/${data.id}/drafts/generate`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draft_type: type, purpose_details: purpose || null }),
      });
      setDraft(r.draft);
    } catch (e) {
      setError(e.message);
    }
  };
  const save = async () => {
    try {
      const r = await api(draft.id ? `/api/drafts/${draft.id}` : `/api/cases/${data.id}/drafts`, {
        method: draft.id ? "PATCH" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          current_text: draft.current_text,
          recipient_details: draft.recipient_details,
          purpose_details: draft.purpose_details,
          subject: draft.subject,
          draft_type: draft.draft_type,
        }),
      });
      setDraft(r.draft);
      reload();
    } catch (e) {
      setError(e.message);
    }
  };
  return (
    <section className="panel drafts" id="drafts">
      <div className="section-heading">
        <h2>Correspondence drafts</h2>
        <span className="muted">Local only</span>
      </div>
      {!draft && (
        <div className="draft-start">
          <select value={type} onChange={(e) => setType(e.target.value)}>
            <option value="reply">Reply</option>
            <option value="email">Email</option>
            <option value="appeal">Appeal</option>
            <option value="application">Application</option>
            <option value="formal_letter">Formal letter</option>
          </select>
          <input value={purpose} onChange={(e) => setPurpose(e.target.value)} placeholder="Draft purpose (optional)" />
          <button
            className="button primary"
            disabled={data.lifecycle_state === "archived"}
            onClick={generate}
          >
            Generate draft
          </button>
        </div>
      )}
      {draft && (
        <>
          <div className="draft-meta">
            <label>Draft type<select value={draft.draft_type} disabled={data.lifecycle_state === "archived"} onChange={(e) => setDraft({ ...draft, draft_type: e.target.value })}><option value="reply">Reply</option><option value="email">Email</option><option value="appeal">Appeal</option><option value="application">Application</option><option value="formal_letter">Formal letter</option></select></label>
            <label>Recipient / organization<input value={draft.recipient_details || ""} disabled={data.lifecycle_state === "archived"} onChange={(e) => setDraft({ ...draft, recipient_details: e.target.value })} /></label>
            <label>Subject<input value={draft.subject || ""} disabled={data.lifecycle_state === "archived"} onChange={(e) => setDraft({ ...draft, subject: e.target.value })} /></label>
            <label>Purpose<input value={draft.purpose_details || ""} disabled={data.lifecycle_state === "archived"} onChange={(e) => setDraft({ ...draft, purpose_details: e.target.value })} /></label>
          </div>
          <p className="draft-provenance">Source-grounded draft. Bracketed values are details to confirm or edit before use.</p>
          <small className="draft-updated">Last updated {new Date(draft.updated_at).toLocaleString()}</small>
          <textarea
            className="draft-editor"
            value={draft.current_text}
            readOnly={data.lifecycle_state === "archived"}
            onChange={(e) =>
              setDraft({ ...draft, current_text: e.target.value })
            }
          />
          <div className="actions">
            <button
              className="button primary"
              disabled={data.lifecycle_state === "archived"}
              onClick={save}
            >
              Save draft
            </button>
            <button
              className="button"
              disabled={data.lifecycle_state === "archived"}
              onClick={() => navigator.clipboard.writeText(draft.current_text)}
            >
              Copy
            </button>
            <button
              className="button"
              disabled={data.lifecycle_state === "archived"}
              onClick={() => window.print()}
            >
              Print
            </button>
          </div>
        </>
      )}
    </section>
  );
}
function Archive() {
  const [items, setItems] = useState([]);
  useEffect(() => {
    api("/api/cases?lifecycle_state=archived&sort=archived_desc").then((x) =>
      setItems(x.result.items),
    );
  }, []);
  return (
    <div className="narrow">
      <p className="eyebrow">ARCHIVE</p>
      <h1>Closed chapters, kept safely.</h1>
      <p className="lede">
        Archived cases remain viewable and can be restored when you need to work
        on them again.
      </p>
      {items.length ? (
        items.map((c) => (
          <Link className="card row" to={`/cases/${c.id}`} key={c.id}>
            <div>
              <strong>{c.title}</strong>
              <small>
                Archived {new Date(c.archived_at).toLocaleDateString()}
              </small>
            </div>
            <Status value="archived" />
          </Link>
        ))
      ) : (
        <div className="empty">Your archive is empty.</div>
      )}
    </div>
  );
}
function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/new" element={<NewCase />} />
        <Route path="/archive" element={<Archive />} />
        <Route path="/cases/:id" element={<CaseDeskRoute />} />
      </Routes>
    </Layout>
  );
}
createRoot(document.getElementById("root")).render(
  <BrowserRouter>
    <App />
  </BrowserRouter>,
);
