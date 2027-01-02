"""Fit train-all descriptive experimental span and presence heads; never validation evidence."""
import argparse,pathlib,json,time
import numpy as np
import clip_index as c
import span_proposals as p
import presence_gate as g
MANIFEST_SHA="fcc8c069ed0c9da29e03fe5a7ccf8a6f59c3d867eca3f0745fe7ec5b3699401b"
PROPOSAL_SHA="d17b3d16c64f42026aa62a1ff92c6b68be0285a63421e4e05f65df354b02a91c"
PRESENCE_SHA="12c9138550b9c46e7885ac460741a3b97037de13a665cd3e26c62ba108b64bd7"
def serialize(head):
    mu,sd,m=head;return dict(mean=mu.tolist(),std=sd.tolist(),coef=m.coef_[0].tolist(),intercept=float(m.intercept_[0]),parameters=len(mu)+1)
def main():
    a=argparse.ArgumentParser()
    for k in ("manifest","proposal_protocol","presence_protocol","old","new","out"):a.add_argument(k,type=pathlib.Path)
    a=a.parse_args()
    if c.sha(a.manifest)!=MANIFEST_SHA or c.sha(a.proposal_protocol)!=PROPOSAL_SHA or c.sha(a.presence_protocol)!=PRESENCE_SHA:raise ValueError("sealed inputs")
    t=time.monotonic();rows,_=p.build(json.loads(a.manifest.read_text())['sources'],a.old,a.new);prep=time.monotonic()-t
    t=time.monotonic();xf={}
    groups=sorted({r['group'] for r in rows})
    for group in groups:
        train=[r for r in rows if r['group']!=group];held=[r for r in rows if r['group']==group]
        model=p.fit(train,g.COLS)
        for row in held:xf[g.key(row)]=g.query_features(row,model)
    if len(xf)!=len(rows):raise ValueError("OOF feature coverage")
    gate=g.headfit(rows,xf);span=p.fit(rows,g.COLS)
    obj=dict(status="descriptive_train_all_not_production_verified",manifest_sha256=MANIFEST_SHA,proposal_protocol_sha256=PROPOSAL_SHA,presence_protocol_sha256=PRESENCE_SHA,vision_sha256=c.VISION_SHA,text_sha256=c.TEXT_SHA,source_groups=len(groups),query_count=len(rows),heads=dict(span=serialize(span),presence=serialize(gate)),thresholds=dict(span=.5,presence=.8),preparation_s=prep,fit_s=time.monotonic()-t,note="Train-all descriptor solely for explicitly experimental candidate exploration. No independent test or verified presence. Primary gate unchanged.")
    a.out.write_text(json.dumps(obj,indent=2,allow_nan=False)+'\n');print(json.dumps({k:v for k,v in obj.items() if k!='heads'}))
if __name__=="__main__":main()
