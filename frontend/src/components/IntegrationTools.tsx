import { useEffect, useState } from "react";
import { requestJson } from "../api";
import { formatIstDateTime } from "../workspace";

type WorkerReport =
  | {state:"waiting"}
  | {state:"stale";checked_at:string}
  | {state:"recent";checked_at:string;auto_discovery:boolean;email:boolean;telegram:boolean;providers:Record<string,boolean>};

function WorkerPanel({worker,provider,model}:{worker:WorkerReport;provider:string;model:string}){
  if(worker.state==="waiting") return <p>Waiting for the first worker check-in.</p>;
  if(worker.state==="stale") return <p role="alert">Last worker check-in was {formatIstDateTime(worker.checked_at)}. Check the worker before relying on alerts or scheduled searches.</p>;
  const ai = provider==="ollama" ? "Local Ollama selected" :
    worker.providers[provider] ? provider+" key present" : provider+" key missing";
  return <section aria-label="Worker configuration">
    <p>Worker checked in {formatIstDateTime(worker.checked_at)}</p>
    <ul>
      <li>Scheduled discovery · {worker.auto_discovery?"On":"Off · run searches manually"}</li>
      <li>Telegram · {worker.telegram?"Credentials present":"Missing bot token or chat ID"}</li>
      <li>Email · {worker.email?"Credentials present":"Missing SMTP settings or owner email, or invalid port"}</li>
      <li>AI · {ai}{model.trim()?"":" · enter a model name to use AI"}</li>
    </ul>
    <small>These checks only confirm settings are present. No test messages or AI requests are sent.</small>
  </section>;
}

type Inbox = {worker:WorkerReport;configured:boolean;connected:boolean;items:{message:string;at:string;delivery:Record<string,string>}[]};
const callback = location.pathname === "/gmail-return" ? new URLSearchParams(location.search) : null;
if(callback) history.replaceState(null,"","/#settings");
let finishing:Promise<unknown>|undefined;

export function InboxPanel({provider,model}:{provider:string;model:string}){
  const [inbox,set]=useState<Inbox>();
  const [error,fail]=useState("");
  async function load(){
    try {
      if(callback && callback.has("code") && !finishing){
        finishing=requestJson("/api/v1/gmail/finish",{method:"POST",body:JSON.stringify({state:callback.get("state"),code:callback.get("code")})});
        callback.delete("code");callback.delete("state");
        await finishing;
      }
      set(await requestJson<Inbox>("/api/v1/notifications"));
      fail("");
    } catch {fail("Could not refresh. Check your connection and Gmail configuration.");}
  }
  useEffect(()=>{void load();const t=setInterval(load,60000);return ()=>clearInterval(t);},[]);
  return <section className="resume-tools"><h2>Notifications</h2>
    {error && <p role="alert">{error}</p>}
    {inbox && <>
      <WorkerPanel worker={inbox.worker} provider={provider} model={model} />
      <p>Gmail · {inbox.connected?"Linked for read-only checks":inbox.configured?"Ready to connect":"Not configured"}</p>
      {inbox.configured && <button className="secondary" onClick={async()=>{
        try{
          if(inbox.connected){await requestJson("/api/v1/gmail/disconnect",{method:"POST"});await load();}
          else {const res=await requestJson<{url:string}>("/api/v1/gmail/connect",{method:"POST"}); location.assign(res.url);}
        }catch{fail("Gmail connection change could not be confirmed.");}
      }}>{inbox.connected?"Disconnect Gmail":"Connect Gmail"}</button>}
      <small>Mail suggestions require verification. External alerts require server credentials and opt-in above. Quiet hours run from 10 PM to 7 AM IST. Digest delivery starts at 9 AM IST.</small>
      <details><summary>Recent updates ({inbox.items.length})</summary>
        {inbox.items.map((n,i)=><p key={i}>{formatIstDateTime(n.at)} · {n.message} {Object.entries(n.delivery).map(([k,v])=>k+" "+v).join(" · ")}</p>)}
      </details></>}
  </section>;
}

type Preview={text:string;diff:string;can_export:boolean;cover:string;recruiter:string;quality:{missing_sections:string[];passed:boolean}};
export function Materials({oid,rid,onUse,saving}:{oid:string;rid:string;onUse:(url:string,cover:string)=>void;saving:boolean}){
  const [preview,set]=useState<Preview>();
  const [error,fail]=useState(false);
  const url="/api/v1/opportunities/"+oid+"/materials/"+rid;
  return <details onToggle={e=>{if(e.currentTarget.open && !preview) requestJson<Preview>(url).then(set).catch(()=>fail(true));}}>
    <summary>Review tailored resume and drafts</summary>
    {error && <p role="alert">Preview unavailable.</p>}
    {preview && <>
      <p>Check extracted sections against your original before use. The button below saves the tailored PDF to Resumes, downloads the same file and fills a draft for your review.</p>
      {!preview.quality.passed && <p>Review needed. Missing sections · {preview.quality.missing_sections.join(", ") || "Check length and placeholders"}</p>}
      <pre className="tk-ws-pre">{preview.text}</pre>
      {preview.diff && <details><summary>Changes</summary><pre className="tk-ws-pre">{preview.diff}</pre></details>}
      {preview.can_export && <p><a href={url+"?format=pdf"} download>Download PDF</a> · <a href={url+"?format=docx"} download>Download DOCX</a></p>}
      <strong>Cover letter draft</strong><pre className="tk-ws-pre">{preview.cover}</pre>
      {preview.can_export && <button className="primary" disabled={saving} onClick={()=>onUse(url,preview.cover)}>
        {saving?"Saving PDF…":"Use PDF and cover letter in draft"}
      </button>}
      <strong>Recruiter draft</strong><pre className="tk-ws-pre">{preview.recruiter}</pre>
    </>}
  </details>;
}

export function ListingWarnings({items}:{items?: string[]}) {
  if (!items?.length) return null;
  return <aside className="alert" aria-label="Listing warnings">
    <strong>Check before applying</strong>
    <ul>{items.map(item => <li key={item}>{item}</li>)}</ul>
    <small>These automated checks can miss risks or flag legitimate listings.</small>
  </aside>;
}
