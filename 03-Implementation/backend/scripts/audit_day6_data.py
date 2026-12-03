"""Read-only Day 6 audit of M2 mapping/splits and provenance-separated fixtures.
Does not resplit, relabel, tune thresholds or run models. Reports source inconsistencies.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.providers.canonical import CanonicalMapping,key


def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def counts(rows,col):return dict(sorted(Counter(r[col] for r in rows).items()))


def audit(root):
    root=Path(root); mapping=CanonicalMapping(root/'mapping'); paths=list((root/'mapping').glob('*.csv'))
    result={'mapping':mapping.diagnostics,'splits':{},'issues':[],'split_overlaps':{},'limitations':[
        'Metadata only; image files unavailable, near-duplicate image leakage and freeze approval cannot be established.',
        'Synthetic fixtures are never included in model metrics. Manual set is not assumed admitted or final.',
        'multi and unknown are preserved dataset labels; runtime marks them uncertain. No row removed.']}
    all_rows={};ids={};color_raw=defaultdict(set)
    for r in mapping.color_rows:color_raw[key(r['original_colour'])].add(r['colour_family'])
    for split in ('train','val','test'):
        p=root/'processed'/f'{split}.csv';paths.append(p);rows=read(p);ids[split]={r['id'] for r in rows}
        issues=Counter();examples=[]
        for r in rows:
            pid=r['id'];ty=r['master_5'];col=r['colour_family'];group=r['canonical_group']
            flags=[]
            if not pid:flags.append('MISSING_ID')
            if not ty or not col or not group:flags.append('MISSING_CANONICAL_LABEL')
            if ty not in mapping.categories:flags.append('UNEXPECTED_MASTER_5')
            if col not in mapping.color_families:flags.append('UNEXPECTED_COLOR_FAMILY')
            k=tuple(key(r[c]) for c in ('articleType','subCategory','masterCategory'))
            vals=mapping.composite.get(k,set())
            if (ty,group) not in vals:flags.append('COMPOSITE_CATEGORY_MAPPING_DISAGREES_OR_MISSING')
            raw=key(r['baseColour'])
            if raw and col not in color_raw.get(raw,set()):flags.append('COLOR_MAPPING_DISAGREES_OR_MISSING')
            if not raw and col!='unknown':flags.append('MISSING_BASE_COLOR_NOT_UNKNOWN')
            if flags:
                issues.update(flags)
                if len(examples)<20:examples.append({'product_id':pid,'issues':flags,'category_fields':[r[c] for c in ('articleType','subCategory','masterCategory','master_5','canonical_group')],'color_fields':[r['baseColour'],col]})
            all_rows[pid]=(split,r)
        dup=len(rows)-len(ids[split]);issue_counts=dict(issues)
        result['splits'][split]={'rows':len(rows),'unique_ids':len(ids[split]),'duplicate_ids':dup,
            'blank_ids':sum(not r['id'] for r in rows),'master_5_distribution':counts(rows,'master_5'),
            'colour_family_distribution':counts(rows,'colour_family'),'blank_image_refs':sum(not r['image_path'] for r in rows),
            'blank_original_colors':sum(not r['baseColour'] for r in rows),'issue_counts':issue_counts,'issue_examples':examples}
        if issues or dup:result['issues'].append({'split':split,'duplicate_ids':dup,'row_issues':issue_counts})
    for a,b in [('train','val'),('train','test'),('val','test')]:
        n=len(ids[a]&ids[b]);result['split_overlaps'][f'{a}/{b}']=n
        if n:result['issues'].append({'overlap':f'{a}/{b}','count':n})
    result['total_rows']=sum(x['rows'] for x in result['splits'].values());result['total_unique_ids']=len(all_rows)
    result['observed_categories']=sorted(set(r['master_5'] for _,r in all_rows.values()))
    result['observed_colors']=sorted(set(r['colour_family'] for _,r in all_rows.values()))
    result['metadata_split_status']='PASS' if not result['issues'] else 'REVIEW_SOURCE_ISSUES'
    p=root/'processed'/'Synthetic Match.csv';paths.append(p);rows=read(p);syn=Counter();not_applicable=Counter()
    for r in rows:
        ref=all_rows.get(r['source_product_id'])
        if ref is None:syn['UNKNOWN_SOURCE_ID']+=1
        elif ref[0]!=r['split']:syn['SPLIT_DISAGREEMENT']+=1
        else:
            orig=ref[1]
            for f in ('master_5','canonical_group','baseColour','colour_family'):
                if r['orig_'+f]!=orig[f]:syn['ORIGINAL_'+f.upper()+'_DISAGREEMENT']+=1
        if not r['gen_master_5'] and r['category_modified']=='False':not_applicable['CATEGORY_NOT_GENERATED']+=1
        elif r['gen_master_5'] not in mapping.categories:syn['INVALID_GENERATED_CATEGORY']+=1
        if not r['gen_colour_family'] and r['color_modified']=='False':not_applicable['COLOR_NOT_GENERATED']+=1
        elif r['gen_colour_family'] not in mapping.color_families:syn['INVALID_GENERATED_COLOR']+=1
        if r['data_origin']!='synthetic_rule_based' or r['is_synthetic'].casefold() not in ('true','1','yes'):syn['PROVENANCE_FLAG_DISAGREEMENT']+=1
    result['synthetic']={'rows':len(rows),'unique_fixture_ids':len({r['fixture_id'] for r in rows}),
        'split_distribution':counts(rows,'split'),'fixture_type_distribution':counts(rows,'fixture_type'),
        'mismatch_type_distribution':counts(rows,'mismatch_type'),'issue_counts':dict(syn),'not_applicable_fields':dict(not_applicable),'purpose':'deterministic behavior tests only; same-master detailed differences outside five-class comparison'}
    manuals=list((root/'manual_test_set').glob('*.csv'))
    if len(manuals)!=1:raise ValueError('Expected exactly one supplied manual working set')
    p=manuals[0];paths.append(p);rows=read(p);manual=Counter();disagreements=[]
    for r in rows:
        ref=all_rows.get(r['source_product_id'])
        if not ref:manual['UNKNOWN_SOURCE_ID']+=1
        elif ref[0]!='test' or r['split']!='test':manual['NOT_HELD_OUT_TEST_SOURCE']+=1
        else:
            for f in ('master_5','canonical_group','baseColour','colour_family'):
                if r['true_'+f]!=ref[1][f]:
                    manual['TRUE_'+f.upper()+'_DISAGREEMENT']+=1
                    disagreements.append({'case_id':r['manual_case_id'],'source_id':r['source_product_id'],'field':f,'manual':r['true_'+f],'metadata':ref[1][f]})
        if not r['admission_status'].strip():manual['MISSING_ADMISSION_STATUS']+=1
        if not r['final_label'].strip():manual['MISSING_FINAL_LABEL']+=1
    result['manual']={'rows':len(rows),'unique_case_ids':len({r['manual_case_id'] for r in rows}),
        'unique_source_ids':len({r['source_product_id'] for r in rows}),'issue_counts':dict(manual),'metadata_disagreements':disagreements,
        'category_verdicts':counts(rows,'category_verdict'),'color_verdicts':counts(rows,'color_verdict'),
        'admission_status':counts(rows,'admission_status'),'final_labels':counts(rows,'final_label'),
        'labellers':counts(rows,'labeller_id'),'status':'PENDING_INDEPENDENT_REVIEW_AND_ADMISSION',
        'evaluation':'BLOCKED: no approved final labels, no verified real CV predictions, no signed threshold freeze'}
    result['file_sha256']={str(p.relative_to(root)).replace('\\','/'):sha(p) for p in sorted(paths)}
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--data-dir',type=Path,default=ROOT/'data');p.add_argument('--output',type=Path,default=ROOT/'evidence/day6_data_audit.json');a=p.parse_args()
    result=audit(a.data_dir);a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('total_rows','total_unique_ids','metadata_split_status','issues','split_overlaps','synthetic','manual')},indent=2));raise SystemExit(0 if not result['issues'] else 1)
