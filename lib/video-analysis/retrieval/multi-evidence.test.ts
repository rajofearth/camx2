import test from "node:test";
import assert from "node:assert/strict";
import {retrieveMultiEvidence, type RecordingEvidence} from "./multi-evidence";
const f=(frameIndex:number,ts:number,sceneSummary:string)=>({
 frameIndex,timestampMs:ts,timestampLabel:"00:"+String(ts/1000).padStart(2,"0"),
 sceneSummary,visibleObjects:[],events:[],continuityNotes:[],rawText:"",modelKey:"fixture",latencyMs:0,imagePath:"dummy",width:100,height:100,
});
const r=(id:string, summaries:string[], gaps:number[]=[]):RecordingEvidence=>{
 const all=summaries.map((s,i)=>f(i,1000*i,s));
 return {job:{jobId:id,fingerprint:id.repeat(64),sourceFileName:id+".mp4",progress:{stage:"completed",totalFrames:all.length,completedFrames:all.length-gaps.length,completionRatio:1,failedFrameIndices:gaps}},
 frames:all.filter(x=>!gaps.includes(x.frameIndex)),
 manifest:{fingerprint:id.repeat(64),sourceFileName:id+".mp4",sourceByteLength:1,videoPath:"dummy",frameCount:all.length,createdAt:"now",frames:all}};
};
test("different recordings use unique sample IDs and don't conflate same timestamps",()=>{
 const out=retrieveMultiEvidence({recordings:[r("a",["red truck"]),r("b",["red truck"])],question:"Where is the red truck?",range:null});
 assert.equal(out.citations.length,2);assert.notEqual(out.citations[0].id,out.citations[1].id);assert.equal(out.evidenceStatus,"candidate_unverified");
});
test("negative query does not force top match",()=>{
 const out=retrieveMultiEvidence({recordings:[r("a",["blue truck","empty road"]),r("b",["a bird"])],question:"Where is the helicopter?",range:null});
 assert.equal(out.citations.length,0);assert.equal(out.evidenceStatus,"insufficient_evidence");assert.match(out.answer,/does not prove/);
});
test("hard range excludes samples outside the requested interval",()=>{
 const out=retrieveMultiEvidence({recordings:[r("a",["red truck","blue road","red truck"])],question:"red truck",range:{startMs:1000,endMs:1000}});
 assert.equal(out.citations.length,0);assert.equal(out.coverage[0].available,1);
});
test("missing samples are reported, not interpolated",()=>{
 const out=retrieveMultiEvidence({recordings:[r("a",["red truck","red truck","red truck"],[1])],question:"red truck",range:null});
 assert.deepEqual(out.citations.map(c=>c.frameIndex),[0,2]);assert.equal(out.coverage[0].partial,true);assert.equal(out.coverage[0].expected,3);
});
test("summary is bounded separately for each recording",()=>{
 const out=retrieveMultiEvidence({recordings:[r("a",Array(20).fill("road")),r("b",Array(20).fill("dog"))],question:"Summarize the footage",range:null});
 assert.equal(out.citations.length,6);assert.equal(out.coverage[0].returned,3);assert.equal(out.coverage[1].returned,3);
});
test("manifest mismatch and duplicate frames are not counted as new observations",()=>{
 const rec=r("a",["red truck","red truck"]);
 const out=retrieveMultiEvidence({recordings:[{...rec,frames:[rec.frames[0],rec.frames[0],{...rec.frames[1],timestampMs:9000}]}],question:"red truck",range:null});
 assert.equal(out.citations.length,1);assert.equal(out.coverage[0].available,1);assert.equal(out.coverage[0].partial,true);
});
