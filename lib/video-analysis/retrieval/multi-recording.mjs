// Deterministic read-only evidence selection; never calls an inference provider.
export function queryRecordedEvidence(request, recordings) {
  const fail=(message,status=400)=>({ok:false,status,message});
  const allowed=new Set(['colors','brightness','pixel-change','candidates','overview']);
  const ids=request?.recordingIds;
  if(!Array.isArray(ids)||ids.length<1||ids.length>8||ids.some(x=>typeof x!=='string'||!x||x.length>128)||new Set(ids).size!==ids.length)return fail('Select 1–8 unique recording IDs.');
  if(!allowed.has(request.intent))return fail('Unsupported evidence intent; choose colors, brightness, pixel-change, candidates, or overview.');
  if(request.candidateLabel!==undefined&&(request.intent!=='candidates'||typeof request.candidateLabel!=='string'||!request.candidateLabel.trim()||request.candidateLabel.length>64))return fail('Invalid candidate label filter.');
  const label=request.candidateLabel?.trim().toLowerCase();
  const maxSamples=request.maxSamplesPerRecording??4;
  if(!Number.isInteger(maxSamples)||maxSamples<1||maxSamples>6)return fail('maxSamplesPerRecording must be 1–6.');
  const ranges=request.ranges??[];
  if(!Array.isArray(ranges)||ranges.length>ids.length)return fail('Invalid ranges.');
  const byRange=new Map();
  for(const r of ranges){
    if(!r||!ids.includes(r.recordingId)||byRange.has(r.recordingId)||!Number.isSafeInteger(r.startMs)||!Number.isSafeInteger(r.endMs)||r.startMs<0||r.endMs<r.startMs)return fail('Invalid or duplicate recording range.');
    byRange.set(r.recordingId,r);
  }
  const selected=[];
  for(const id of ids){const r=recordings.find(x=>x.recordingId===id);if(!r)return fail('A selected recording does not exist.',404);selected.push(r);}
  const citations=[],statements=[],coverage=[];
  for(const r of selected){
    const range=byRange.get(r.recordingId);
    const frames=Array.isArray(r.frames)?r.frames:[];
    // The persisted schema permits fractional millisecond source PTS. Never round or discard them.
    const sampled=frames.filter(f=>Number.isFinite(f.timestampMs)&&f.timestampMs>=0&&f.timestampMs<=Number.MAX_SAFE_INTEGER&&Number.isSafeInteger(f.frameIndex)&&f.frameIndex>=0&&f.observation?.version===1).sort((a,b)=>a.timestampMs-b.timestampMs||a.frameIndex-b.frameIndex);
    const seen=new Set(),unique=sampled.filter(f=>{const key=`${f.frameIndex}:${f.timestampMs}`;if(seen.has(key))return false;seen.add(key);return true;});
    const scoped=unique.filter(f=>!range||(f.timestampMs>=range.startMs&&f.timestampMs<=range.endMs));
    const eligible=scoped.filter(f=>{
      const o=f.observation;
      if(request.intent==='candidates')return o.detector!=='unavailable'&&(!label||o.candidates.some(c=>c.label.toLowerCase()===label));
      if(request.intent==='pixel-change')return o.changedPixelPercent!==null;
      return true;
    });
    const size=Math.min(maxSamples,eligible.length);
    const shown=r.status!=='completed'?[]:size<=1?eligible.slice(0,size):Array.from({length:size},(_,i)=>eligible[Math.floor(i*(eligible.length-1)/(size-1))]);
    const sourceName=String(r.sourceName??'Recording').split(/[\\/]/).pop().replace(/[\x00-\x1f\x7f]/g,'').slice(0,180);
    const item={recordingId:r.recordingId,sourceName,totalSampleCount:unique.length,selectedSampleCount:scoped.length,matchingSampleCount:eligible.length,displayedSampleCount:shown.length,detectorUnavailableSamples:scoped.filter(f=>f.observation.detector==='unavailable').length,requestedRange:range?{startMs:range.startMs,endMs:range.endMs}:null,firstSampleMs:scoped[0]?.timestampMs??null,lastSampleMs:scoped.at(-1)?.timestampMs??null,coverageType:'discrete-samples',status:r.status==='completed'?'complete':'not-ready'};
    coverage.push(item);
    if(r.status!=='completed'){statements.push({recordingId:r.recordingId,text:'Recording analysis is not complete.',citationIds:[]});continue;}
    if(!shown.length){statements.push({recordingId:r.recordingId,text:scoped.length===0?'No actual sample is available in the selected range.':request.intent==='candidates'?'No matching tentative candidate is available in the selected samples. This is not proof of absence.':'Requested observation is unavailable in the selected samples.',citationIds:[]});continue;}
    for(const f of shown){
      const o=f.observation;
      const id=`${r.recordingId}:${f.frameIndex}:${f.timestampMs}`;
      const parts=[];
      if(request.intent==='colors'||request.intent==='overview')parts.push(o.colors.length?`Coarse colors: ${o.colors.map(c=>`${c.label} ${c.percent}%`).join(', ')}.`:'No coarse colors recorded.');
      if(request.intent==='brightness'||request.intent==='overview')parts.push(`Mean brightness: ${o.meanBrightnessPercent}%.`);
      if(request.intent==='pixel-change'||request.intent==='overview')parts.push(o.changedPixelPercent===null?'No preceding sample for pixel comparison.':`Pixel difference versus preceding sample: ${o.changedPixelPercent}%.`);
      if(request.intent==='candidates'||request.intent==='overview'){
        const candidates=o.candidates.filter(c=>!label||c.label.toLowerCase()===label);
        parts.push(o.detector==='unavailable'?'Detector unavailable.':candidates.length?`Tentative candidate boxes: ${candidates.map(c=>`${c.label} ×${c.count}, model score ${(c.confidence*100).toFixed(0)}%`).join('; ')}.`:'No above-threshold candidate in this sample; not proof of absence.');
      }
      const modelVersion=typeof f.modelKey==='string'&&/^[A-Za-z0-9_.-]{1,128}$/.test(f.modelKey)?f.modelKey:'unknown';
      citations.push({id,recordingId:r.recordingId,sourceName,frameIndex:f.frameIndex,startMs:f.timestampMs,endMs:f.timestampMs,evidenceType:'sample-observation',modelVersion});
      statements.push({recordingId:r.recordingId,text:parts.join(' '),citationIds:[id]});
    }
  }
  const supported=new Set(citations.map(c=>c.recordingId));
  const answerStatus=supported.size===0?'insufficient':supported.size===selected.length?'supported':'partial';
  return {ok:true,answerStatus,statements,citations,coverage,limitations:['Discrete samples only, not continuous observation.','Pixel difference is not motion tracking.','Detector boxes and scores are tentative, not verified counts or proof of absence.','No identity, action, cause, or incident inference.']};
}
