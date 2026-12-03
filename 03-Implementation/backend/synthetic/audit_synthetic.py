"""Read-only source audit; derived rule fixtures are not real model evidence."""
import argparse, json, zipfile
from pathlib import Path
import pandas as pd

def run(archive, quarantine, output):
    with zipfile.ZipFile(archive) as z:
        d = pd.read_csv(z.open('processed/Synthetic Match.csv'), dtype={'source_product_id':str})
        ref = pd.concat([pd.read_csv(z.open(f'processed/{s}.csv'), dtype={'id':str}).assign(split=s) for s in ('train','val','test')], ignore_index=True)
    q = pd.read_csv(quarantine, dtype={'product_id':str})
    if d.fixture_id.duplicated().any() or ref.id.duplicated().any(): raise ValueError('Duplicate IDs')
    if not d.is_synthetic.astype(str).str.lower().eq('true').all() or not d.data_origin.eq('synthetic_rule_based').all() or not d.label_source.eq('auto_generated_by_rule').all(): raise ValueError('Invalid provenance')
    m = d.merge(ref[['id','split','master_5','colour_family','baseColour','canonical_group']],left_on='source_product_id',right_on='id',suffixes=('','_ref'),how='left',validate='many_to_one')
    if m.id.isna().any() or m.split.ne(m.split_ref).any(): raise ValueError('Missing source or wrong split')
    for a,b in [('orig_master_5','master_5'),('orig_colour_family','colour_family'),('orig_baseColour','baseColour'),('orig_canonical_group','canonical_group')]:
        if m[a].ne(m[b]).any(): raise ValueError('Source label disagreement: '+a)
    for attr,orig,gen,scopes in [('category','orig_master_5','gen_master_5',['category','category_and_color']),('color','orig_colour_family','gen_colour_family',['color','category_and_color'])]:
        mask=d.fixture_scope.isin(scopes)
        if d.loc[mask,gen].isna().any() or d.loc[~mask,gen].notna().any(): raise ValueError('Unexpected scope: '+attr)
        d['expected_'+attr+'_verdict']='NOT_IN_SCOPE'
        d.loc[mask,'expected_'+attr+'_verdict']=d.loc[mask,orig].eq(d.loc[mask,gen]).map({True:'MATCH',False:'MISMATCH'})
    d['expected_scoped_verdict']=d[['expected_category_verdict','expected_color_verdict']].eq('MISMATCH').any(axis=1).map({True:'MISMATCH',False:'MATCH'})
    d['source_quarantined']=d.source_product_id.isin(q.product_id)
    d['evaluation_role']='DETERMINISTIC_RULE_FIXTURE_ONLY'
    d.loc[d.mismatch_type.eq('color_family_wrong'),'evaluation_role']='MAPPING_INCONSISTENCY_FIXTURE_ONLY'
    kept=d.loc[~d.source_quarantined].copy()
    summary={'original_fixtures':len(d),'source_id_or_split_errors':0,'source_label_disagreements':0,'duplicate_fixture_ids':0,'quarantined_fixtures':int(d.source_quarantined.sum()),'retained_fixtures':len(kept),'retained_by_split':kept.split.value_counts().to_dict(),'original_scoped_verdicts':d.expected_scoped_verdict.value_counts().to_dict(),'retained_scoped_verdicts':kept.expected_scoped_verdict.value_counts().to_dict(),'original_fixture_type_disagreements':int(d.fixture_type.eq('synthetic_mismatch').ne(d.expected_scoped_verdict.eq('MISMATCH')).sum()),'mapping_inconsistency_fixtures_retained':int(kept.mismatch_type.eq('color_family_wrong').sum()),'real_model_metrics':None}
    output.mkdir(parents=True,exist_ok=True)
    kept.to_csv(output/'synthetic_clean_scoped.csv',index=False)
    d.loc[d.source_quarantined].to_csv(output/'synthetic_quarantined.csv',index=False)
    d.loc[d.fixture_type.eq('synthetic_mismatch').ne(d.expected_scoped_verdict.eq('MISMATCH'))].to_csv(output/'scope_disagreements.csv',index=False)
    (output/'synthetic_audit.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--archive',type=Path,required=True); p.add_argument('--quarantine',type=Path,required=True); p.add_argument('--output',type=Path,required=True); a=p.parse_args(); run(a.archive,a.quarantine,a.output)
