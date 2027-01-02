import ast,subprocess,types,itertools,math,json,hashlib
from pathlib import Path
base=Path(__file__).resolve().parent;cpp=base/'temporal_parity_cpp'
# Extract only the two small reviewed pure formatting methods from the public
# upstream processor. No model loading or arbitrary repository execution.
path=base/'public-qwen3-vl-processing.py';src=path.read_text()
tree=ast.parse(src)
fns=[n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name in {'replace_video_token','_calculate_timestamps'}]
assert len(fns)==2
for f in fns:
 for a in f.args.args:a.annotation=None
 f.returns=None
env={}
exec(compile(ast.Module(body=fns,type_ignores=[]),str(path),'exec'),env)
class Grid:
 def __init__(self,t,h,w): self.v=[t,h,w]
 def __getitem__(self,k): return Grid(0,1,1).set(self.v[k]) if isinstance(k,slice) else self.v[k]
 def set(self,v): self.v=v;return self
 def prod(self):return math.prod(self.v)
P=type('P',(),{**env,'video_processor':types.SimpleNamespace(merge_size=2,temporal_patch_size=2),'vision_start_token':'<|vision_start|>','video_token':'<|video_pad|>','vision_end_token':'<|vision_end|>'})()
def cmd(*a):return subprocess.check_output([str(cpp),*map(str,a)],text=True)
for name,indices,fps,h,w in [('regular',[0,5,10,15],5,2,3),('odd_pad',[0,7,15],4,1,2),('50s_schedule',[i for i in range(16)],16/50.03,2,2)]:
 t=[i/fps for i in indices]
 g=(len(indices)+1)//2
 expected=P.replace_video_token({'video_grid_thw':[Grid(g,h*2,w*2)],'video_metadata':[types.SimpleNamespace(frames_indices=indices.copy(),fps=fps)]},0)
 actual=cmd('prompt',2,h*w,*t);assert actual==expected,(name,actual,expected)
 # Actual authorized tokenizer encodes exact public synthetic prompt; ensure distinct contiguous pad runs.
 out=subprocess.check_output([str(base/'skyvision-src/build-historical/vqa-cli'),'--model',str(base/'marlin-2b-q8_0.gguf'),'--tokenizer',str(base/'private-tokenizer/tokenizer.json'),'--ask','prefix'+actual+'suffix','--dump-ids'],text=True,stderr=subprocess.DEVNULL)
 ids=list(map(int,out.splitlines()[0].split(':',1)[1].split()))
 pad=248057; groups=[list(v) for k,v in itertools.groupby(ids,lambda x:x==pad) if k];assert list(map(len,groups))==[h*w]*g
 assert ids.count(248053)==ids.count(248054)==g
 # Independent literal 3D grid reference: Qwen3.5 splits video grid into T groups each with t=1.
 ax=[[],[],[]];visual=[];cur=0;i=0
 for k,run in itertools.groupby(ids,lambda x:x==pad):
  r=list(run);n=len(r)
  if not k:
   for j in range(n):
    for a in ax:a.append(cur+j)
   cur+=n
  else:
   assert n==h*w
   for y in range(h):
    for x in range(w):
     ax[0].append(cur);ax[1].append(cur+y);ax[2].append(cur+x);visual.append(i+y*w+x)
   cur=max(max(a) for a in ax)+1
  i+=n
 delta=max(max(a) for a in ax)+1-len(ids)
 cppout=cmd('positions',pad,g,h,w,*ids).splitlines()
 assert list(map(int,cppout[0].split()))==ax[0]+ax[1]+ax[2]+list(range(len(ids)))
 assert list(map(int,cppout[1].split()))==visual
 assert int(cppout[2])==delta
 for k in range(3): assert list(map(int,cppout[3+k].split()))==[len(ids)+k+delta]*3+[len(ids)+k]
 print(json.dumps({'case':name,'groups':g,'pad_runs':list(map(len,groups)),'prompt_sha256':hashlib.sha256(actual.encode()).hexdigest(),'tokens':len(ids),'delta':delta,'first_next_position':len(ids)+delta,'result':'PASS'}))
# Broken pad run length / group count rejected; no stale visual index reuse.
r=subprocess.run([str(cpp),'positions','248057','2','2','2','1','248057','2'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
assert r.returncode!=0
print("PASS exact public processor formatting, private tokenizer special runs, independent position and decode continuation checks, failure case.")
