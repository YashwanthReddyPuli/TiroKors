import { useEffect, useState } from "react";
import { ListingWarnings } from "./IntegrationTools";
import { requestJson } from "../api";
import { AnalyticsPanel, ApplicationBoard, ApplicationReviewPanel, formatIstDateTime, type ApplicationRecord } from "../workspace";

const base = "/api/v1/applications";
type Row = ApplicationRecord & {reviewWarnings?:string[];revision:number; transitions:string[]; resumeAvailable:boolean};
type EventRow = {revision:number; at:string; status:string; action:string; note:string};
type Group = {total:number;interview_rate:number;key:string; applied:number; interviews:number; offers:number};
type Stats = {summary:{conversion_funnel:Record<string,number>;applications_per_day:Record<string,number>;average_response_time_hours:number|null;rejection_rate:number;applied_denominator:number; interview_conversion_rate:number; response_rate:number;
  source_performance:Group[];role_performance:Group[];resume_version_performance:Group[]};total:number; due:string[]; upcoming:string[]; by_status:Record<string,number>};
const reason = (e:unknown) => e instanceof Error ? e.message : "Unable to save. Refresh and check the current record.";
let focusId = "";

export function Prepare({opportunity,url,row,saved,seed,onDirty}:{
  seed?:{id:string;cover:string}; onDirty?:()=>void;
  opportunity:string; url?:string|null; row?:Row; saved?:(r:Row)=>void
}) {
  const [resumes,setResumes]=useState<{id:string;name:string}[]|null>(null);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [opened,setOpened] = useState(!!seed);
  useEffect(() => {
    if (!opened || resumes) return;
    const ctrl = new AbortController();
    requestJson<{id:string;name:string}[]>("/api/v1/resumes", {signal:ctrl.signal})
      .then(setResumes).catch(e=>{if(!ctrl.signal.aborted)setError(reason(e));});
    return () => ctrl.abort();
  }, [opened,resumes]);
  return <details className="packet" open={opened} onToggle={e=>{
    setOpened(e.currentTarget.open);
  }}>
    <summary>{row ? "Edit draft and reset approval" : "Prepare application"}</summary>
    {error && <p role="alert">{error}</p>}
    {resumes?.length===0 && <a href="#resumes">Upload a resume first</a>}
    {!!resumes?.length && <form onChange={onDirty} onSubmit={async e=>{
      e.preventDefault();
      const values=Object.fromEntries(new FormData(e.currentTarget));
      setBusy(true);setError("");
      try {
        const result=await requestJson<Row>(base,{method:"POST",body:JSON.stringify({
          opportunity_id:opportunity,revision:row?.revision,...values,
        })});
        focusId=result.id;
        if(saved) saved(result); else window.location.hash="applications";
      } catch(err){setError(reason(err));} finally {setBusy(false);}
    }}>
      <label>Resume<select name="resume_id" required defaultValue={row?.selectedResumeVersionId??seed?.id??""}>
        <option value="">Choose a version</option>
        {resumes.map(r=><option key={r.id} value={r.id}>{r.name} · {r.id.slice(0,6)}</option>)}
      </select></label>
      <label>Destination URL<input type="url" name="destination" required pattern="https://.*" placeholder="https://…" defaultValue={url??""}/></label>
      <label>Cover letter (optional)<textarea name="cover_letter" rows={6} maxLength={12000} defaultValue={row?.draftPayload?.coverLetterBody??seed?.cover??""}/></label>
      <small>Verify the destination yourself. Saving does not send anything.</small>
      <button disabled={busy} className="primary">Save for review</button>
    </form>}
  </details>;
}

function History({row}:{row:Row}) {
  const [items,setItems]=useState<EventRow[]>([]);
  const [failed,setFailed]=useState(false);
  useEffect(()=>{requestJson<EventRow[]>(base+"/"+row.id+"/history").then(setItems).catch(()=>setFailed(true));},[row.id,row.revision]);
  return <details className="packet"><summary>Activity history</summary>
    {failed && <p role="alert">History unavailable.</p>}
    {items.map(e=><p key={e.revision}>{formatIstDateTime(e.at)} IST · {e.action} · {e.status} {e.note}</p>)}
  </details>;
}

export function Tracker(){
  const [rows,setRows]=useState<Row[]|null>(null);
  const [stats,setStats]=useState<Stats>();
  const [id,setId]=useState(focusId);
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [reload,setReload]=useState(0);
  useEffect(()=>{
    let active=true;
    const load=()=>Promise.all([requestJson<Row[]>(base),requestJson<Stats>("/api/v1/analytics")])
      .then(([items,counts])=>{if(active){setRows(items);setStats(counts);}})
      .catch(e=>{if(active)setError(reason(e));});
    void load();
    const timer=window.setInterval(load,60000);
    return ()=>{active=false;clearInterval(timer);};
  },[reload]);
  const row=rows?.find(r=>r.id===id)??rows?.[0];
  function saved(next:Row){
    setId(next.id);setRows(prev=>[next,...(prev??[]).filter(r=>r.id!==next.id)]);
    setReload(n=>n+1);setError("");
  }
  async function change(action:string,body:object){
    if(!row||busy)return;
    setBusy(true);setError("");
    try {
      saved(await requestJson<Row>(base+"/"+row.id+action,{
        method:action?"POST":"PATCH",body:JSON.stringify({revision:row.revision,...body}),
      }));
    }catch(e){setError(reason(e));}finally{setBusy(false);}
  }
  return <section className="page tracker" aria-label="Applications">
    {error && <div role="alert">{error} <button className="secondary" onClick={()=>{setError("");setReload(n=>n+1);}}>Refresh</button></div>}
    {stats && <div className="tracker-stats">
      <a href="/api/v1/analytics?format=csv" download>Export CSV</a><a href="/api/v1/analytics?format=json" download>Export JSON</a>
      <strong>{stats.total} tracked</strong><span>{stats.summary.applied_denominator} applied</span>
      <span>{stats.upcoming.length} interviews ahead</span><span>{stats.by_status.offer??0} offers</span>
      <span>{stats.due.length} follow-ups due</span>
      {rows?.filter(r=>stats.due.includes(r.id)).map(r=><button className="secondary" key={r.id} onClick={()=>setId(r.id)}>{r.company} · due</button>)}
    </div>}
    {stats && stats.summary.applied_denominator>0 && <details className="packet">
      <summary>Application analytics · {Math.round(stats.summary.response_rate*100)}% response · {Math.round(stats.summary.interview_conversion_rate*100)}% interview</summary>
      <AnalyticsPanel report={{
        totalRecords:stats.total,appliedDenominator:stats.summary.applied_denominator,
        interviewConversionRate:stats.summary.interview_conversion_rate,
        responseRate:stats.summary.response_rate,rejectionRate:stats.summary.rejection_rate,
        averageResponseTimeHours:stats.summary.average_response_time_hours,
        lowSampleWarning:stats.summary.applied_denominator<5,
        activityByDayIst:Object.entries(stats.summary.applications_per_day).map(([date,count])=>({date,count})),
        funnel:Object.entries(stats.by_status).map(([stage,count])=>({stage,count})),
        sourcePerformance:stats.summary.source_performance.map(g=>({...g,interviewRate:g.interview_rate})),
        resumePerformance:stats.summary.resume_version_performance.map(g=>({...g,interviewRate:g.interview_rate,
          key:(rows?.find(r=>r.selectedResumeVersionId===g.key)?.selectedResumeLabel??"Resume")+" · "+g.key.slice(0,6)})),
      }}/>
      <h3>Roles</h3>
      {stats.summary.role_performance.map(g=><p key={g.key}>{g.key} · {g.applied} applied · {g.interviews} interviews · {g.offers} offers</p>)}
    </details>}
    <ApplicationBoard applications={rows??[]} state={!rows?"loading":rows.length?"ready":"empty"}
      selectedApplicationId={row?.id} onSelectApplication={setId}/>
    {row && <div key={row.id+":"+row.revision} className="tracker-review">
      <ListingWarnings items={row.reviewWarnings} />
      {!row.resumeAvailable && <p role="alert">The original resume was removed. Its filename and version ID remain in history.</p>}
      {["prepared","approved","failed"].includes(row.status) &&
        <Prepare opportunity={row.opportunityId} row={row} url={row.applyUrl} saved={saved}/>}
      <ApplicationReviewPanel application={row} busy={busy}
        onApprovePayload={row.resumeAvailable?(_,hash)=>change("/approve",{payload_hash:hash}):undefined}
        onConfirmSubmission={(_,outcome,note)=>change("/confirm",{outcome,note,payload_hash:row.draftPayload?.payloadHash})}/>
      {row.status==="needs_review" && <p role="alert">Check the portal before proceeding. Record how you verified the outcome below.</p>}
      <form className="packet" onSubmit={e=>{
        e.preventDefault();
        const data=new FormData(e.currentTarget);
        const status=String(data.get("status")||"");
        const interview=data.get("interview");
        const follow=data.get("follow");
        void change("",{status:status||undefined,note:data.get("note"),
          interview_at:interview?interview+":00+05:30":undefined,
          follow_up_at:follow?follow+":00+05:30":data.has("clear")?null:undefined});
      }}>
        <h3>Update tracking</h3>
        {!!row.transitions.length && <label>Move to<select name="status">
          <option value="">Keep current status</option>
          {row.transitions.map(s=><option value={s} key={s}>{s.replace("_"," ")}</option>)}
        </select></label>}
        {["applied","interview"].includes(row.status) && <>
          <label>Interview time (IST) · select interview status<input type="datetime-local" name="interview"/></label>
          <label>Follow-up reminder (IST)<input type="datetime-local" name="follow"/></label>
          {row.followUpDueAt && <label><input type="checkbox" name="clear"/> Clear follow-up</label>}
        </>}
        <label>Activity note<input name="note" maxLength={1000} required={row.status==="needs_review"}/></label>
        <button className="secondary" disabled={busy}>Save update</button>
      </form>
      <History row={row}/>
    </div>}
  </section>;
}
