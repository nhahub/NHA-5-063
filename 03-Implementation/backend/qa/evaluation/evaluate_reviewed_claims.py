"""Evaluate the actual deterministic NLP only against separately human-approved title claims.
Do not substitute image metadata for title gold or run while approval is pending.
"""
import argparse,hashlib,json,sys
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from app.providers.catalog_nlp import CatalogTitleNLPProvider
from app.providers.canonical import CanonicalMapping
from app.schemas import ListingInput
from release_gate import read,digest,unique

def claim_scores(gold,pred):
    if len(gold)!=len(pred) or not gold:raise ValueError('Nonempty equal-length claims required')
    for state,value in gold:
        if state not in {'PRESENT','ABSENT'} or (state=='PRESENT')!=bool(value):raise ValueError('Invalid gold claim')
    for state,value in pred:
        if state not in {'PRESENT','ABSENT','UNDETERMINED'} or (state=='PRESENT')!=bool(value):raise ValueError('Invalid predicted claim')
    tp=sum(g==p and g[0]=='PRESENT' for g,p in zip(gold,pred));fp=sum(p[0]=='PRESENT' and g!=p for g,p in zip(gold,pred));fn=sum(g[0]=='PRESENT' and g!=p for g,p in zip(gold,pred));n=len(gold)
    return {'n':n,'tp':tp,'fp':fp,'fn':fn,'precision':tp/(tp+fp) if tp+fp else None,'recall':tp/(tp+fn) if tp+fn else None,'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,'exact_claim_accuracy':sum(g==p for g,p in zip(gold,pred))/n,'coverage':sum(p[0]!='UNDETERMINED' for p in pred)/n,'undetermined':sum(p[0]=='UNDETERMINED' for p in pred)}

def approved_claims(rows,signoff,gold_path,manifest,manual_reference,mapping):
    if signoff.get('status')!='APPROVED' or not signoff.get('reviewer_id') or str(signoff['reviewer_id']).upper() in ('AI','AI_ASSISTED_REVIEW') or not signoff.get('approved_at') or signoff.get('gold_sha256')!=digest(gold_path) or signoff.get('dataset_version')!=digest(manifest):raise ValueError('Separate human title-claim approval pending')
    ref=unique(read(manual_reference),'manual_case_id'); ids=unique(read(manifest),'product_id'); claims=unique(rows,'manual_case_id');version=digest(manifest)
    if set(claims)!=set(ref):raise ValueError('Title claim IDs differ from frozen manual source')
    result={}
    for k,r in claims.items():
        old=ref[k];p=r['product_id']
        if p!=old['source_product_id'] or r['seller_title']!=old['seller_title'] or r['split']!='test' or ids[p]['split']!='test' or r['dataset_version']!=version or r['origin']!='manual' or r['language'] not in ('en','ar','mixed','unknown'):raise ValueError('Title claim provenance mismatch: '+k)
        accepted={}
        for a,labels in [('type',mapping.categories),('color',mapping.color_families-{'multi','unknown'})]:
            status=r[a+'_approval']; reviewer=r[a+'_reviewer_id'].strip();author=r['author_id'].strip();state=r['gold_'+a+'_state'];label=r['gold_'+a]
            if status=='HOLD':continue
            if status!='APPROVED' or not reviewer or not author or reviewer==author or reviewer.upper() in ('AI','AI_ASSISTED_REVIEW'):raise ValueError('Pending title-claim adjudication: '+k)
            if state=='PRESENT' and label in labels:accepted[a]=(state,label)
            elif state=='ABSENT' and not label:accepted[a]=(state,None)
            else:raise ValueError('Invalid title-claim label/state: '+k)
        if accepted:result[k]=(r,accepted)
    if not result:raise ValueError('No approved claim rows')
    return result

def predicted_claim(text,attr,mapping):
    value=getattr(text,'claimed_'+attr);canonical,error=mapping.resolve(value,attr)
    if error or any(x in text.extraction_flags for x in (attr.upper()+'_AMBIGUOUS',attr.upper()+'_UNMAPPED')):return 'UNDETERMINED',None
    if canonical is None:return 'ABSENT',None
    return 'PRESENT',canonical

def main():
    p=argparse.ArgumentParser();p.add_argument('--gold',default='review/nlp_claim_gold_M4_v2.csv');p.add_argument('--signoff',default='evaluation/nlp_claim_signoff_M4_v2_PENDING.json');p.add_argument('--manifest',default='qa/split_manifest.csv');p.add_argument('--manual-reference',default='review/manual_approved_M4_v2.csv');p.add_argument('--output',default='evaluation/nlp_claim_results.json');a=p.parse_args()
    try:
        m=CanonicalMapping();rows=approved_claims(read(a.gold),json.loads(Path(a.signoff).read_text(encoding='utf-8-sig')),a.gold,a.manifest,a.manual_reference,m)
        nlp=CatalogTitleNLPProvider();groups=defaultdict(lambda:[[],[]]);out=[]
        version=hashlib.sha256(b''.join((ROOT/f).read_bytes() for f in ['app/providers/catalog_nlp.py','app/providers/real_nlp.py','app/lexicons/colors.py','app/lexicons/clothes.py'])+m.version.encode()).hexdigest()
        for k,(r,accepted) in rows.items():
            li=ListingInput(listing_id=r['listing_id'],product_id=r['product_id'],image_path_or_upload_ref='test/'+r['product_id']+'.jpg',seller_title=r['seller_title']);text=nlp.extract(li)
            assert all(li.seller_title[s.start:s.end]==s.text for s in text.source_spans)
            record={'case_id':k,'product_id':r['product_id'],'listing_id':r['listing_id'],'split':'test','language':r['language'],'predicted_language':text.language_tag.value,'model_version':version,'dataset_version':r['dataset_version'],'origin':'manual','is_stub':False,'text_claims':text.model_dump(mode='json'),'attributes':{}}
            for attr,g in accepted.items():
                pred=predicted_claim(text,attr,m);record['attributes'][attr]={'gold':g,'prediction':pred}
                for lg in ('all',r['language']):groups[(lg,attr)][0].append(g);groups[(lg,attr)][1].append(pred)
            out.append(record)
        result={'status':'TITLE_CLAIM_EVALUATION_ONLY','model_version':version,'dataset_version':digest(a.manifest),'gold_sha256':digest(a.gold),'signoff_sha256':digest(a.signoff),'groups':{lg+'/'+attr:claim_scores(*v) for (lg,attr),v in groups.items()},'predictions':out}
        Path(a.output).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8');print('Wrote',a.output)
    except (ValueError,KeyError,TypeError,OSError) as exc:p.exit(2,'EVALUATION BLOCKED: '+str(exc)+'\n')
if __name__=='__main__':main()
