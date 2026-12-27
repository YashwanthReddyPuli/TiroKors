import { Prepare } from "./Tracker";
import { Materials } from "./IntegrationTools";
import { useEffect, useState, type FormEvent } from "react";
import { requestJson, fetchPreferences } from "../api";

type Resume = { id: string; name: string; skills: string[]; created_at: string };
type Report = {
  score: number | null; ats: number | null; matched: string[]; missing: string[];
  flags?: string[]; priority: string[]; ai: string;
};
const endpoint = "/api/v1/resumes";
const message = (e: unknown) => e instanceof Error ? e.message : "Request failed. Try again.";

function useResumes() {
  const [items, setItems] = useState<Resume[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    requestJson<Resume[]>(endpoint, {signal: controller.signal})
      .then(setItems).catch(e => { if (!controller.signal.aborted) setError(message(e)); });
    return () => controller.abort();
  }, []);
  return {items, setItems, error, setError};
}

export function ResumeFiles() {
  const {items, setItems, error, setError} = useResumes();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    if ((data.get("file") as File).size > 10 * 1024 * 1024) {
      setError("Choose a file of 10 MB or less."); return;
    }
    setBusy(true); setError(""); setNotice("");
    try {
      const row = await requestJson<Resume>(endpoint, { method: "POST", body: data });
      if (items?.some(item => item.id === row.id)) setNotice("Already in your library.");
      else { setItems([row, ...(items ?? [])]); setNotice("Resume added. Select an internship in Discover to compare."); }
      form.reset();
    } catch (e) { setError(message(e)); }
    finally { setBusy(false); }
  }
  return <section className="page" aria-label="Resumes">
    <section className="panel resume-tools">
      <h2>Resume library</h2>
      <p>Upload a text-based PDF or DOCX up to 10 MB. Only extracted text and file details are saved locally.</p>
      <form onSubmit={submit}>
        <input type="file" name="file" aria-label="Choose resume" required accept=".pdf,.docx" />
        <button className="primary" disabled={!items || busy}>{busy ? "Reading…" : "Add resume"}</button>
      </form>
      {notice && <p role="status">{notice}</p>}
      {error && <p role="alert">{error}</p>}
      {!items && !error && <p>Loading resumes…</p>}
      {items?.map(row => <article key={row.id}>
        <strong>{row.name}</strong>
        <small>{new Date(row.created_at).toLocaleString("en-IN",{timeZone:"Asia/Kolkata"})} IST</small>
        <p>{row.skills.join(" · ") || "No recognized skills"}</p>
        <button className="secondary" disabled={busy} onClick={async () => {
          if (!window.confirm("Remove this resume and its match history?")) return;
          setBusy(true); setNotice(""); setError("");
          try {
            await requestJson(endpoint+"/"+row.id, {method:"DELETE"});
            setItems(items.filter(r => r.id !== row.id));
          } catch (e) { setError(message(e)); } finally { setBusy(false); }
        }}>Remove</button>
      </article>)}
    </section>
  </section>;
}

export function ResumeMatch({id,url}: {id:string;url?:string|null}) {
  const {items, setItems, error, setError} = useResumes();
  const [seed, setSeed] = useState<{id:string;cover:string;key:number}>();
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  async function useTailored(path:string,cover:string) {
    if (dirty && !window.confirm("Replace the unsaved application fields with these materials?")) return;
    setSaving(true); setError("");
    try {
      const result = await fetch(path+"?format=pdf",{cache:"no-store",redirect:"error"});
      if (!result.ok || !result.headers.get("content-type")?.startsWith("application/pdf"))
        throw new Error("PDF creation failed. Check the preview.");
      const pdf = await result.blob();
      const name = "Tailored-"+id.slice(0,8)+".pdf";
      const data = new FormData();
      data.append("file",pdf,name);
      const saved = await requestJson<Resume>(endpoint,{method:"POST",body:data});
      if (!controller.active) return;
      setItems(list=>list?.some(r=>r.id===saved.id) ? list : [...(list??[]),saved]);
      setRanking(undefined);
      setSeed(prev=>({id:saved.id,cover,key:(prev?.key??0)+1}));
      setDirty(false);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(pdf);
      link.download = saved.name;
      link.click();
      window.setTimeout(()=>URL.revokeObjectURL(link.href),60000);
    } catch (e) {setError(message(e));}
    finally {setSaving(false);}
  }
  const [ranking,setRanking] = useState<(Report & {id:string;name:string})[]>();
  async function rank() {
    setBusy(true); setError("");
    try {
      setRanking(await requestJson<(Report & {id:string;name:string})[]>(
        "/api/v1/opportunities/"+id+"/resume-ranking"
      ));
    } catch(e) { setError(message(e)); }
    finally { setBusy(false); }
  }
  const [choice, setChoice] = useState("");
  const [ai, setAi] = useState(false);
  const [provider, setProvider] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState(false);
  const [controller] = useState(() => ({active: true}));
  useEffect(() => {
    controller.active = true;
    fetchPreferences().then(p => setProvider(p.ai_provider)).catch(() => setProvider(""));
    return () => { controller.active = false; };
  }, [controller]);
  async function compare() {
    setBusy(true); setReport(null); setError("");
    try {
      const job = await requestJson<{task_id:string}>("/api/v1/opportunities/"+id+"/match", {
        method:"POST", body:JSON.stringify({resume_id: choice || items?.[0].id, ai, provider: ai ? provider : null}),
      });
      for (let i = 0; i < 120; i++) {
        await new Promise(resolve => setTimeout(resolve, 1000));
        if (!controller.active) return;
        const data = await requestJson<{status:string; summary: Report}>("/api/v1/tasks/"+job.task_id);
        if (data.status === "completed") { setReport(data.summary); return; }
        if (data.status === "failed") throw new Error("Match failed. Check the worker.");
      }
      setError("Still waiting for the worker. Try again later.");
    } catch (e) { setError(message(e)); } finally { setBusy(false); }
  }
  return <section className="resume-tools">
    <h3>Resume match</h3>
    {error && <p role="alert">{error}</p>}
    {items?.length === 0 && <a href="#resumes">Add a resume to compare skills</a>}
    {!!items?.length && <>
      <select aria-label="Resume for comparison" disabled={busy || saving} value={choice || items[0].id}
        onChange={e => {setChoice(e.target.value); setReport(null);}}>
        {items.map(row => <option key={row.id} value={row.id}>{row.name} · {row.id.slice(0,6)}</option>)}
      </select>
      {provider && <label><input type="checkbox" disabled={busy} checked={ai}
        onChange={e => {setAi(e.target.checked);setReport(null);}} /> Send matched and missing skill names to {provider} for gap priorities</label>}
      <button className="primary" disabled={busy} onClick={compare}>{busy ? "Comparing…" : "Compare skills"}</button>
      {items.length > 1 && <button className="secondary" disabled={busy || saving} onClick={rank}>
        Compare all resumes locally
      </button>}
      {ranking && <section aria-label="Local resume comparison">
        <strong>Skill coverage by version</strong>
        <p>Sorted by coverage, then ATS estimate. Select a version to review its gaps and materials.</p>
        {ranking.map(r => <button className="secondary" key={r.id} disabled={saving || busy}
          aria-pressed={(choice || items[0].id) === r.id}
          onClick={() => {setChoice(r.id); setAi(false); setReport(r);}}>
          {r.name} · {r.id.slice(0,6)} · {r.score === null ? "No skill evidence" : r.score+"% · ATS "+r.ats+"/100"}
        </button>)}
      </section>}
      <Materials key={choice || items[0].id} oid={id} rid={choice || items[0].id} onUse={useTailored} saving={saving} />
      {report && <div role="status">
        {report.score === null ? <p>No recognized skills in this listing. No score available.</p> : <>
          <strong>{report.score}% skill coverage · ATS estimate {report.ats}/100</strong>
          <p>Found in resume: {report.matched.join(", ") || "None"}</p>
          <p>Not found: {report.missing.join(", ") || "None"}</p>
          {report.flags?.map(flag => <p key={flag}>{flag}</p>)}
          {report.priority.length > 0 && <p>Suggested priorities: {report.priority.join(", ")}</p>}
          {["unconfigured","fallback"].includes(report.ai) && <p>AI unavailable. Showing local results.</p>}
          <small>Keyword and readability estimates only. Listing mentions may be optional.</small>
        </>}
      </div>}
    </>}
    {seed && <p role="status">Tailored PDF added to Resumes. Check your download and edit the draft before saving.</p>}
    <fieldset disabled={saving} style={{border:0,padding:0,margin:0,minWidth:0}}>
      <Prepare key={seed?.key??0} opportunity={id} url={url} seed={seed} onDirty={()=>setDirty(true)} />
    </fieldset>
  </section>;
}
