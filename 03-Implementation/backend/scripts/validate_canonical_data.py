"""Read-only CSV mapping/split validation. No imports, model inference, or data mutation."""
from __future__ import annotations
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

MAP_FIELDS = {
    'article_to_group.csv': ('articleType', 'canonical_group'),
    'category_mapping.csv': (('articleType','subCategory','masterCategory'), ('master_5','canonical_group')),
    'colour_mapping.csv': ('original_colour', 'colour_family'),
    'master_category_mapping.csv': ('original_master_category', 'master_5'),
    'rare_groups.csv': (('master_5','canonical_group'), ('master_5','canonical_group')),
    'subcategory_to_group.csv': ('subCategory', 'canonical_group'),
}
REQUIRED = {'id','masterCategory','subCategory','articleType','baseColour','colour_family','canonical_group','master_5'}
SPLITS = ('train','val','test')

def read_csv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames: raise ValueError(f'{path.name}: missing header')
        return reader.fieldnames, list(reader)

def mapping_check(rows, keys, values):
    keys=(keys,) if isinstance(keys,str) else keys
    values=(values,) if isinstance(values,str) else values
    definitions=defaultdict(set); duplicate_rows=0; seen=set(); empty_keys=0
    for row in rows:
        k=tuple(row[c].strip().casefold() for c in keys)
        v=tuple(row[c].strip().casefold() for c in values)
        if not all(k): empty_keys+=1; continue
        if (k,v) in seen: duplicate_rows+=1
        seen.add((k,v)); definitions[k].add(v)
    conflicts={ '|'.join(k): [list(v) for v in sorted(vs)] for k,vs in definitions.items() if len(vs)>1}
    return {'rows':len(rows),'unique_keys':len(definitions),'duplicate_definitions':duplicate_rows,
            'empty_keys':empty_keys,'conflicts':conflicts,'conflict_count':len(conflicts)}

def validate(mapping_dir:Path,processed_dir:Path):
    result={'mappings':{},'splits':{},'split_overlaps':{},'errors':[],'warnings':[]}
    for filename,(keys,values) in MAP_FIELDS.items():
        path=mapping_dir/filename
        if not path.is_file(): result['errors'].append(f'missing mapping {filename}');continue
        fields,rows=read_csv(path)
        expected=set((keys,) if isinstance(keys,str) else keys)|set((values,) if isinstance(values,str) else values)
        if not expected.issubset(fields): result['errors'].append(f'{filename}: missing columns {sorted(expected-set(fields))}');continue
        result['mappings'][filename]=mapping_check(rows,keys,values)
        if result['mappings'][filename]['conflict_count']:
            result['warnings'].append(f'{filename}: conflicting mapping keys')
    all_ids={}; label_values={}
    for split in SPLITS:
        path=processed_dir/f'{split}.csv'
        if not path.is_file():result['errors'].append(f'missing split {split}.csv');continue
        fields,rows=read_csv(path)
        if not REQUIRED.issubset(fields):result['errors'].append(f'{split}: missing columns {sorted(REQUIRED-set(fields))}');continue
        ids=Counter(r['id'].strip() for r in rows)
        all_ids[split]=set(ids)-{''}
        missing={field:sum(not r[field].strip() for r in rows) for field in fields}
        result['splits'][split]={'rows':len(rows),'columns':fields,'missing_values':missing,
            'duplicate_ids':sum(c-1 for id,c in ids.items() if id and c>1),'blank_ids':ids[''],
            'master_5_distribution':dict(sorted(Counter(r['master_5'].strip() for r in rows).items())),
            'canonical_group_distribution':dict(sorted(Counter(r['canonical_group'].strip() for r in rows).items())),
            'colour_family_distribution':dict(sorted(Counter(r['colour_family'].strip() for r in rows).items()))}
        for col in ('master_5','canonical_group','colour_family'):
            label_values.setdefault(col,set()).update(r[col].strip() for r in rows if r[col].strip())
        if result['splits'][split]['duplicate_ids']:result['warnings'].append(f'{split}: duplicate product IDs')
        if result['splits'][split]['blank_ids']:result['warnings'].append(f'{split}: missing product IDs')
    for i,left in enumerate(SPLITS):
        for right in SPLITS[i+1:]:
            if left in all_ids and right in all_ids:
                n=len(all_ids[left]&all_ids[right]); result['split_overlaps'][f'{left}/{right}']=n
                if n: result['warnings'].append(f'{left}/{right}: product ID overlap {n}')
    result['observed_canonical_labels']={k:sorted(v) for k,v in label_values.items()}
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mapping-dir',type=Path,required=True)
    parser.add_argument('--processed-dir',type=Path,required=True)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    report=validate(args.mapping_dir,args.processed_dir)
    body=json.dumps(report,indent=2,ensure_ascii=False)
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(body+'\n',encoding='utf-8')
    print(body)
    return 1 if report['errors'] else 0
if __name__=='__main__':raise SystemExit(main())
