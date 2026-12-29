"use client";
import { useEffect, useRef, useState, type FormEvent, type JSX } from "react";
import Link from "next/link";
import type { RecordedEvidenceResult, RecordedQuery } from "@/lib/video-analysis/retrieval/multi-recording.mjs";
type Job={recordingId:string;sourceName:string;status:string;sampleCount:number;updatedAt:string};
type Result=Extract<RecordedEvidenceResult,{ok:true}>;
type Citation=Result["citations"][number];
type Range={start:string;end:string};
const intents: {value:RecordedQuery["intent"];label:string;description:string}[]=[
  {value:"overview",label:"Compare observations",description:"Sampled color, brightness, pixel differences and tentative objects."},
  {value:"candidates",label:"Find tentative objects",description:"Detector candidate boxes, not verified object presence."},
  {value:"colors",label:"Compare colors",description:"Coarse color proportions in selected samples."},
  {value:"brightness",label:"Compare brightness",description:"Mean brightness at cited sample timestamps."},
  {value:"pixel-change",label:"Compare pixel change",description:"Difference from the preceding sample; not motion tracking."},
];
const button="min-h-10 px-3 border border-op-border hover:border-op-border-active focus-visible:outline-2 focus-visible:outline-op-silver disabled:opacity-40";
const input="w-full min-h-10 bg-op-base border border-op-border px-3 text-sm focus:outline-none focus:border-op-silver";
const formatTime=(ms:number)=>{const s=Math.max(0,ms)/1000;return `${Math.floor(s/60)}:${(s%60).toFixed(3).padStart(6,"0")}`;};
export default function MultiRecordingPage():JSX.Element {
  const [jobs,setJobs]=useState<Job[]>([]),[selected,setSelected]=useState<string[]>([]),[ranges,setRanges]=useState<Record<string,Range>>({});
  const [intent,setIntent]=useState<RecordedQuery["intent"]>("overview"),[label,setLabel]=useState(""),[result,setResult]=useState<Result|null>(null);
  const [catalogState,setCatalogState]=useState<"loading"|"ready"|"error">("loading"),[catalogNotice,setCatalogNotice]=useState("");
  const [busy,setBusy]=useState(false),[error,setError]=useState(""),[preview,setPreview]=useState<Citation|null>(null),[mediaError,setMediaError]=useState(false);
  const [catalogVersion,setCatalogVersion]=useState(0);
  const queryAbort=useRef<AbortController|null>(null),videoRef=useRef<HTMLVideoElement|null>(null),previewPanelRef=useRef<HTMLElement|null>(null);
  useEffect(()=>{
    const ctl=new AbortController();
    setCatalogState("loading");
    fetch("/api/video-analysis/query/catalog",{cache:"no-store",signal:ctl.signal}).then(async r=>{
      const data=await r.json();
      if(!r.ok||!data.ok||!Array.isArray(data.jobs))throw new Error(data.message||"Unable to load recordings.");
      if(ctl.signal.aborted)return;
      setJobs(data.jobs);setCatalogState("ready");
      setSelected(old=>old.filter(id=>data.jobs.some((j:Job)=>j.recordingId===id)));
      setCatalogNotice([data.truncated?"Showing the 200 most recently updated records.":"",data.unreadable?`${data.unreadable} unreadable record(s) omitted.`:""].filter(Boolean).join(" "));
    }).catch(e=>{if(!ctl.signal.aborted){setCatalogState("error");setCatalogNotice(e instanceof Error?e.message:"Could not load recordings.");}});
    return()=>ctl.abort();
  },[catalogVersion]);
  useEffect(()=>()=>queryAbort.current?.abort(),[]);
  const invalidate=()=>{queryAbort.current?.abort();queryAbort.current=null;setBusy(false);setResult(null);setPreview(null);setError("");};
  const toggle=(id:string)=>{invalidate();setSelected(old=>old.includes(id)?old.filter(x=>x!==id):old.length<8?[...old,id]:old);};
  const changeRange=(id:string,field:keyof Range,value:string)=>{invalidate();setRanges(old=>({...old,[id]:{...(old[id]??{start:"",end:""}),[field]:value}}));};
  const seek=(cit:Citation)=>{
    setMediaError(false);setPreview(cit);
    if(videoRef.current&&preview?.recordingId===cit.recordingId&&videoRef.current.readyState>=1)videoRef.current.currentTime=cit.startMs/1000;
    if(window.matchMedia("(max-width:1279px)").matches)requestAnimationFrame(()=>{previewPanelRef.current?.focus({preventScroll:true});previewPanelRef.current?.scrollIntoView({block:"nearest",behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth"});});
  };
  const submit=async(e:FormEvent)=>{
    e.preventDefault();if(!selected.length||busy)return;
    invalidate();
    const selectedRanges:NonNullable<RecordedQuery["ranges"]>[number][]=[];
    for(const id of selected){
      const r=ranges[id];if(!r||(!r.start&&!r.end))continue;
      const a=Number(r.start),b=Number(r.end),startMs=Math.round(a*1000),endMs=Math.round(b*1000);
      if(!r.start||!r.end||!Number.isSafeInteger(startMs)||!Number.isSafeInteger(endMs)||a<0||b<a){setError("Enter a valid start and end time for each selected range.");return;}
      selectedRanges.push({recordingId:id,startMs,endMs});
    }
    const ctl=new AbortController();queryAbort.current=ctl;setBusy(true);
    const body:RecordedQuery={recordingIds:selected,intent,ranges:selectedRanges,maxSamplesPerRecording:4,...(intent==="candidates"&&label.trim()?{candidateLabel:label.trim()}: {})};
    try{
      const r=await fetch("/api/video-analysis/query",{method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(body),signal:ctl.signal});
      const data:RecordedEvidenceResult=await r.json();
      if(!r.ok||!data.ok)throw new Error(!data.ok?data.message:"Query failed.");
      if(!ctl.signal.aborted)setResult(data);
    }catch(e){if(!ctl.signal.aborted)setError(e instanceof Error?e.message:"Query failed.");}
    finally{if(!ctl.signal.aborted)setBusy(false);}
  };
  const chosen=intents.find(x=>x.value===intent)!;
  return <div className="h-full overflow-y-auto bg-op-base p-4 sm:p-6">
    <div className="mx-auto max-w-[1500px]">
      <header className="mb-6 flex flex-wrap justify-between items-start gap-4 border-b border-op-border pb-5">
        <div><h1 className="text-2xl font-semibold text-foreground">Compare recordings</h1><p className="mt-1 text-sm text-op-text-sec">Select local recordings and inspect the samples behind each answer.</p></div>
        <Link href="/analysis/query" className={button+" flex items-center text-sm"}>Single recording query</Link>
      </header>
      <div className="grid gap-5 xl:grid-cols-[minmax(260px,320px)_minmax(0,1fr)_minmax(270px,340px)]">
        <aside className="min-w-0 border border-op-border bg-op-surface p-4">
          <div className="flex justify-between items-center gap-2 mb-3"><h2 className="text-base font-medium">Recordings</h2>
            <button type="button" className={button+" text-sm"} onClick={()=>{invalidate();setCatalogVersion(v=>v+1);}}>Refresh</button></div>
          <p className="text-xs text-op-text-sec mb-3">{selected.length}/8 selected · only local evidence recordings</p>
          {catalogNotice&&<p role={catalogState==="error"?"alert":"status"} className="text-sm text-op-text-sec mb-3">{catalogNotice}</p>}
          {catalogState==="loading"&&<p role="status" className="text-sm text-op-text-sec">Loading saved recordings…</p>}
          {catalogState==="ready"&&!jobs.length&&<p className="text-sm text-op-text-sec">No saved evidence recordings. <Link className="underline" href="/analysis">Analyze a video first.</Link></p>}
          <div className="space-y-2">
            {jobs.map(j=><div key={j.recordingId} className={"border p-3 "+(selected.includes(j.recordingId)?"border-op-silver bg-op-elevated":"border-op-border")}>
              <label className="flex items-start gap-3 cursor-pointer min-h-11"><input type="checkbox" className="mt-1 size-4 shrink-0 accent-op-silver" checked={selected.includes(j.recordingId)} disabled={!selected.includes(j.recordingId)&&selected.length>=8} onChange={()=>toggle(j.recordingId)}/><span className="min-w-0"><span className="block break-all text-sm font-medium">{j.sourceName}</span><span className="block mt-1 text-xs text-op-text-sec">{j.status==="completed"?"Ready":j.status} · {j.sampleCount} samples</span></span></label>
              {selected.includes(j.recordingId)&&<div className="mt-2 grid grid-cols-2 gap-2"><label className="text-xs text-op-text-sec">Start (s)<input type="number" min="0" step=".001" inputMode="decimal" className={input+" mt-1 font-mono"} value={ranges[j.recordingId]?.start??""} placeholder="Any" onChange={e=>changeRange(j.recordingId,"start",e.target.value)}/></label><label className="text-xs text-op-text-sec">End (s)<input type="number" min="0" step=".001" inputMode="decimal" className={input+" mt-1 font-mono"} value={ranges[j.recordingId]?.end??""} placeholder="Any" onChange={e=>changeRange(j.recordingId,"end",e.target.value)}/></label></div>}
            </div>)}
          </div>
        </aside>
        <main className="min-w-0 space-y-5">
          <form onSubmit={submit} className="border border-op-border bg-op-surface p-5 space-y-4">
            <h2 className="text-lg font-medium">What would you like to inspect?</h2>
            <label className="block text-sm text-op-text-sec">Question type<select className={input+" mt-2"} value={intent} onChange={e=>{invalidate();setIntent(e.target.value as RecordedQuery["intent"]);}}>{intents.map(i=><option value={i.value} key={i.value}>{i.label}</option>)}</select></label>
            <p className="text-xs text-op-text-sec">{chosen.description}</p>
            {intent==="candidates"&&<label className="block text-sm text-op-text-sec">Object label (optional)<input maxLength={64} type="text" value={label} onChange={e=>{invalidate();setLabel(e.target.value);}} className={input+" mt-2"} placeholder="e.g. dog"/></label>}
            <button type="submit" className="w-full min-h-11 bg-op-elevated border border-op-silver hover:bg-op-base focus-visible:outline-2 focus-visible:outline-op-silver disabled:opacity-40 text-sm font-medium" disabled={!selected.length||busy||catalogState!=="ready"}>{busy?"Reading samples…":"Query selected recordings"}</button>
            {error&&<p role="alert" className="text-sm text-op-text-sec">{error}</p>}
          </form>
          {!result?<div className="border border-op-border p-6 bg-op-surface text-sm text-op-text-sec"><h2 className="text-base text-foreground mb-2">Evidence results</h2>Choose recordings and a question type. Answers cite actual samples; unsampled times stay unknown.</div>:
            <section className="border border-op-border bg-op-surface" aria-label="Evidence results">
              <div className="p-4 border-b border-op-border"><h2 className="text-lg font-medium">Evidence results</h2><p role="status" className="text-sm text-op-text-sec mt-1">{result.answerStatus==="supported"?"Samples found across all selected sources.":result.answerStatus==="partial"?"Partial evidence; not every selected source supports this query.":"Insufficient evidence in the selected samples."}</p></div>
              {result.coverage.map(c=><div key={c.recordingId} className="p-4 border-b border-op-border last:border-b-0">
                <h3 className="font-medium break-all">{c.sourceName}</h3>
                <p className="mt-1 mb-3 text-xs text-op-text-sec">{c.selectedSampleCount}/{c.totalSampleCount} samples in range · {c.displayedSampleCount} cited · {c.status==="not-ready"?"Analysis incomplete":"Discrete samples"}</p>
                <div className="space-y-3">{result.statements.filter(s=>s.recordingId===c.recordingId).map((s,i)=><div key={i} className="text-sm leading-relaxed sm:flex sm:items-start sm:justify-between sm:gap-3"><p className="min-w-0">{s.text}</p><div className="flex flex-wrap gap-2 mt-2 sm:mt-0 sm:shrink-0">{s.citationIds.map(id=>{const cit=result.citations.find(x=>x.id===id);return cit&&<button type="button" key={id} className={button+" text-xs font-mono min-h-8"} onClick={()=>seek(cit)} aria-label={`Inspect ${cit.sourceName} at ${formatTime(cit.startMs)}`}>{formatTime(cit.startMs)}</button>;})}</div></div>)}</div>
              </div>)}
            </section>}
        </main>
        <aside className="min-w-0 space-y-4 xl:sticky xl:top-0 xl:self-start">
          <section ref={previewPanelRef} tabIndex={-1} className="border border-op-border bg-op-surface p-4 focus-visible:outline-2 focus-visible:outline-op-silver"><h2 className="text-base font-medium mb-3">Source preview</h2>
            {preview?<><p className="text-sm break-all mb-2">{preview.sourceName}</p><video key={preview.recordingId} ref={videoRef} src={`/api/video-analysis/query/media/${preview.recordingId}`} controls muted playsInline preload="metadata" className="w-full aspect-video bg-black object-contain" onLoadedMetadata={e=>{e.currentTarget.currentTime=preview.startMs/1000;}} onError={()=>setMediaError(true)} aria-label="Selected source video"/><p className="mt-2 text-xs text-op-text-sec font-mono">Sample {preview.frameIndex+1} · {formatTime(preview.startMs)}</p>{mediaError&&<p role="alert" className="mt-2 text-sm">Original recording is unavailable or unsupported. The cached citation remains visible.</p>}</>:<p className="text-sm text-op-text-sec">Select a cited timestamp to open its original recording here.</p>}
          </section>
          <section className="border border-op-border bg-op-surface p-4"><h2 className="text-base font-medium mb-2">What these answers mean</h2><p className="text-sm leading-relaxed text-op-text-sec">This is a deterministic query over cached evidence, not a generative chat. Pixel differences are not motion tracking; detector boxes are tentative. No identity, action, cause or confirmed absence is inferred.</p></section>
        </aside>
      </div>
    </div>
  </div>;
}
