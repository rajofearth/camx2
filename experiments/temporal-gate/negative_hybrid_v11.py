"""Posthoc combination of independent fold-trained V11 presence and V9b rank."""
import argparse,pathlib,json
from movinet_retrieval import summary
def key(r):return r['file'],r['group'],r['query']
def main():
    a=argparse.ArgumentParser()
    for k in ('negative','proposal','out'):a.add_argument(k,type=pathlib.Path)
    a=a.parse_args()
    j=json.load(a.negative.open());b=json.load(a.proposal.open())
    if j['manifest_sha256']!=b['manifest_sha256']:raise ValueError('manifest mismatch')
    ss=j['per_query']['ungated'];s={key(r):r for r in ss}
    rows=b['per_query']['learned_quality']
    if len(ss)!=len(s) or set(s)!={key(r) for r in rows} or len(rows)!=len(s):raise ValueError('query mismatch')
    output={}
    for th in [.5,.8,.95]:
        rr=[]
        for r in rows:
            joint=s[key(r)]
            if joint['expected']!=r['expected']:raise ValueError('label mismatch')
            d=dict(r);d['presence_score']=joint['presence_score'];d['gate_pass']=d['presence_score']>=th
            if not d['gate_pass']:d.update(candidates=[],candidate_scores=[],best_iou=[0.]*len(d['expected']),positive_query_hit=False,negative_candidate=False)
            rr.append(d)
        output[str(th)]=rr
    res=dict(status='posthoc_development_only_combination_not_confirmatory',note='Same source group folds, independent head learned per fold. Architecture selection after V11 scores; not an independent quality test or promotion.',summary={k:summary(v) for k,v in output.items()},per_query=output)
    a.out.write_text(json.dumps(res,indent=2)+'\n');print(res['summary'])
if __name__=='__main__':main()
