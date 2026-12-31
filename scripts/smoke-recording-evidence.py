import pathlib,json,datetime,uuid,urllib.request,urllib.error,os,argparse
from PIL import Image
from playwright.sync_api import sync_playwright
# Use a brand-new temporary data directory served by a separate local CamX2 dev process.
# Never run against the user's real video-analysis store.
parser=argparse.ArgumentParser()
parser.add_argument("--base",default="http://127.0.0.1:3812")
parser.add_argument("--fixture-dir",required=True,type=pathlib.Path)
parser.add_argument("--screenshot",type=pathlib.Path)
args=parser.parse_args()
base=args.base
root=args.fixture_dir/"video-analysis"
if root.exists() and any(root.iterdir()):raise ValueError("Refusing to write into a pre-existing recording store")

ids=[]
for c, name, notes, missing in [
 ("a","contract-A.mp4",["red truck","parked red truck","empty lane"],[1]),
 ("b","contract-B.mp4",["red truck","blue car","blue car"],[]),
 ("c","not-selected.mp4",["red truck","red truck","red truck"],[]),
]:
  fp=c*64;job=str(uuid.uuid5(uuid.NAMESPACE_DNS, "camx-test-"+c));ids.append(job);d=root/fp;(d/"frame-artifacts").mkdir(parents=True,exist_ok=True);(d/"frames").mkdir(exist_ok=True)
  now=datetime.datetime.now(datetime.timezone.utc).isoformat()
  config={"provider":"local-openai","baseUrl":"http://127.0.0.1:9999","apiToken":"","frameModelKey":"fixture","summaryModelKey":"fixture","embeddingModelKey":"fixture"}
  j=dict(ok=True,jobId=job,fingerprint=fp,sourceFileName=name,status="completed",progress=dict(stage="completed",totalFrames=3,completedFrames=3-len(missing),completionRatio=(3-len(missing))/3,failedFrameIndices=missing),provider="local-openai",cache=dict(fingerprint=fp,cacheHit=True,source="disk"),createdAt=now,updatedAt=now,providerConfig=config)
  (d/"job.json").write_text(json.dumps(j))
  frames=[]
  for i,note in enumerate(notes):
    f=dict(frameIndex=i,timestampMs=1000*i,timestampLabel=f"00:0{i}",imagePath=f"sample-{i}",width=160,height=160)
    frames.append(f)
    Image.new("RGB",(160,160),(40+i*60,80,100)).save(d/"frames"/f"frame-{i+1:06d}.png")
    if i not in missing:
      (d/"frame-artifacts"/f"{i:06d}.json").write_text(json.dumps(dict(**f,sceneSummary=note,visibleObjects=[],events=[],continuityNotes=[],rawText="",modelKey="contract-fixture",latencyMs=0)))
  (d/"manifest.json").write_text(json.dumps(dict(fingerprint=fp,sourceFileName=name,sourceByteLength=1,videoPath="fixture",frameCount=3,createdAt=now,frames=frames)))
def req(path,body=None):
  r=urllib.request.Request(base+path,data=json.dumps(body).encode() if body is not None else None,headers={"content-type":"application/json"})
  try:
    with urllib.request.urlopen(r,timeout=90) as resp:return resp.status,json.load(resp)
  except urllib.error.HTTPError as e:return e.code,json.load(e)
code,data=req("/api/video-analysis/recordings")
assert code==200 and len(data["recordings"])==3,(code,data)
code,data=req("/api/video-analysis/recordings/chat",{"jobIds":ids[:2],"question":"red truck"})
assert code==200 and {x["jobId"] for x in data["citations"]}==set(ids[:2]),(code,data)
assert data["coverage"][0]["partial"] and "not-selected" not in data["answer"]
code,data=req("/api/video-analysis/recordings/chat",{"jobIds":ids[:2],"question":"helicopter"})
assert code==200 and not data["citations"] and data["evidenceStatus"]=="insufficient_evidence"
code,data=req("/api/video-analysis/recordings/chat",{"jobIds":ids[:2],"question":"red truck", "timeRange":{"start":"00:01","end":"00:02"}})
assert code==200 and not data["citations"],data
assert req("/api/video-analysis/recordings/chat",{"jobIds":[],"question":"test"})[0]==400
assert req("/api/video-analysis/recordings/chat",{"jobIds":[str(uuid.uuid4())],"question":"test"})[0]==404
with urllib.request.urlopen(base+f"/api/video-analysis/recordings/{ids[0]}/sample/0",timeout=60) as response:
  assert response.headers["content-type"]=="image/png"
  assert response.read().startswith(bytes([137,80,78,71,13,10,26,10]))
assert req(f"/api/video-analysis/recordings/{ids[0]}/sample/9")[0]==404
print("HTTP 8/8 passed: actual Next.js routes, seeded contract data")
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path=os.environ.get("CAMX2_BROWSER","/tmp/chromium"),headless=True,args=["--no-sandbox","--disable-dev-shm-usage"])
 page=browser.new_page(viewport={"width":1200,"height":900})
 page.goto(base+"/chat",wait_until="domcontentloaded",timeout=90000)
 page.get_by_role("button",name="Compare recordings").click(timeout=90000)
 page.get_by_text("contract-A.mp4",exact=True).click()
 page.get_by_text("contract-B.mp4",exact=True).click()
 page.locator("textarea").fill("Where is the red truck?")
 page.locator("textarea").press("Enter")
 page.get_by_text("Candidate observations from the selected recordings",exact=False).wait_for(timeout=90000)
 assert "not-selected.mp4 —" not in page.locator("body").inner_text()
 assert page.get_by_text("contract-A.mp4 · 00:00",exact=True).count()==1
 assert page.get_by_text("contract-B.mp4 · 00:00",exact=True).count()==1
 if args.screenshot: page.screenshot(path=str(args.screenshot))
 assert page.get_by_text("2 recordings ready",exact=True).count()==1
 print("Browser /chat selection and citation rendering passed (seeded contract data).")
 browser.close()
