"""Metadata-only discovery of diverse independently attributed Commons video candidates.
Not license/legal clearance or annotations. No video download, no automatic training.
"""
import argparse,hashlib,html,json,pathlib,re,subprocess,urllib.parse,collections,time
QUERIES={'wildlife':'wildlife feeding','waterlife':'fish swimming underwater','insects':'insect pollinating flower','weather':'clouds moving time lapse weather','water_landscape':'river waterfall flowing','transport':'train arriving station','mechanical':'machine mechanism working','craft':'pottery wheel making','cooking':'cooking preparing food','sports':'bicycle riding cycling','plant':'plant growth time lapse','science':'laboratory experiment demonstration','agriculture':'harvesting farming machinery','construction':'construction crane work','urban':'street traffic pedestrians'}
ALLOWED={'CC BY 4.0','CC BY 3.0','CC BY 2.0','CC BY-SA 4.0','CC BY-SA 3.0','CC BY-SA 2.0','CC0','Public domain'}
def plain(s):return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',s))).strip()
def qsearch(term):
    params=dict(action='query',format='json',generator='search',gsrsearch='filetype:video '+term,gsrnamespace=6,gsrlimit=50,prop='imageinfo',iiprop='url|size|mime|sha1|user|extmetadata',iiextmetadatafilter='Artist|LicenseShortName|LicenseUrl|Credit|ImageDescription|AttributionRequired')
    u='https://commons.wikimedia.org/w/api.php?'+urllib.parse.urlencode(params)
    data=subprocess.check_output(['curl','-fsS','--retry','1','--max-time','50','--max-filesize','3000000','-A','CamX2 Research Corpus/1.0 (metadata-only; https://github.com/rajofearth/camx2)',u]);return json.loads(data),len(data),hashlib.sha256(data).hexdigest(),u

def main():
    p=argparse.ArgumentParser();p.add_argument('out',type=pathlib.Path);a=p.parse_args();out={};all=[];stats={};used_sha=set();used_page=set();used_creator=set();used_uploader=set();old=['fiver, der hellseher','fanny schertzer','inisheer','hopefullyusefulcontribution','simgde','dasupremo','usfws','u.s. fish and wildlife','fish and wildlife service'];
    for k,term in QUERIES.items():
        try:d,n,sha,u=qsearch(term)
        except (subprocess.CalledProcessError,ValueError) as e:stats[k]={'error':str(e)};continue
        if 'error' in d:
            stats[k]={'error_code':d['error'].get('code'),'response_bytes':n,'response_sha256':sha,'api_url':u}
            if d['error'].get('code')=='cirrussearch-too-busy-error':break
            continue
        kept=[]
        for v in d.get('query',{}).get('pages',{}).values():
            i=v.get('imageinfo',[{}])[0];meta=i.get('extmetadata',{});get=lambda key:meta.get(key,{}).get('value','')
            duration=i.get('duration',0);lic=get('LicenseShortName');artist=plain(get('Artist'));credit=plain(get('Credit'));licurl=get('LicenseUrl');up=i.get('user','');creator=artist.casefold();upl=up.casefold()
            if not i.get('mime','').startswith('video/') or not 30<=duration<=180 or not 0<i.get('size',0)<=120_000_000:continue
            if lic not in ALLOWED or not creator or not up or any(s in (creator+' '+upl) for s in old):continue
            # Prefer explicitly declared own work. Public-domain government
            # material with third-party credit must undergo separate review.
            if 'own work' not in credit.casefold():continue
            if lic!='Public domain' and not licurl:continue
            if not i.get('descriptionurl') or not i.get('sha1') or not i.get('url'):continue
            kept.append(dict(domain=k,title=v['title'],pageid=v['pageid'],source_page=i['descriptionurl'],source_url=i['url'],source_sha1=i['sha1'],original_bytes=i['size'],duration_s=duration,creator=artist,uploader=up,credit=credit,license=lic,license_url=licurl,description=plain(get('ImageDescription'))[:400],rights_status='candidate: own-work and license metadata; verify direct page and any third-party rights before acquiring',annotation_status='unreviewed_at_discovery; do not train',reuse_note='attribution and share-alike where required; no media published'))
        out[k]=sorted(kept,key=lambda r:(0 if r['license'].startswith('CC BY ') or r['license'] in {'CC0','Public domain'} else 1,r['original_bytes'],r['title']));stats[k]={'response_bytes':n,'response_sha256':sha,'api_url':u,'accepted_candidates':len(kept)};time.sleep(.3)
    # Round-robin domains; conservative uploader AND artist dedupe prevents
    # recurring sources appearing across groups. Not proof of actor identity.
    while len(all)<100:
        progress=False
        for k in QUERIES:
            if len(all)==100:break
            queue=out.get(k,[])
            while queue:
                r=queue.pop(0);c=r['creator'].casefold();u=r['uploader'].casefold()
                if c in used_creator or u in used_uploader or r['source_sha1'] in used_sha or r['pageid'] in used_page:continue
                used_creator.add(c);used_uploader.add(u);used_sha.add(r['source_sha1']);used_page.add(r['pageid']);all.append(r);progress=True;break
        if not progress:break
    data=dict(status='metadata_only_candidates_not_cleared_or_labeled',source='https://commons.wikimedia.org/wiki/Commons:Machine-readable_data/en',licensing='https://commons.wikimedia.org/wiki/Commons:Licensing',source_count=len(all),creator_uploader_proxy_groups=len(used_creator),source_domains=collections.Counter(r['domain'] for r in all),licenses=collections.Counter(r['license'] for r in all),stats=stats,candidates=all)
    a.out.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n');print(json.dumps({k:v for k,v in data.items() if k not in ['candidates','stats']},indent=2),flush=True)
if __name__=='__main__':main()
