"""M4 integration adapter: exact source-taxonomy groups augment M1's title parser.
No product IDs, test rows, visual evidence or predicted labels enter this lexicon.
"""
from collections import defaultdict
from .canonical import CanonicalMapping
from .real_nlp import RealNLPProvider, find_all_matches, normalize_with_mapping
from ..lexicons.clothes import clothes_lexicon
from ..enums import AttributeName, SourceField
from ..schemas import SourceSpan, TextClaims
from .title_taxonomy import build_title_rules, VERSION

class CatalogTitleNLPProvider(RealNLPProvider):
    meta=RealNLPProvider.meta.model_copy(update={'provider_name':'real_nlp_catalog','note':f'M1 bilingual title parser + M2 groups + {VERSION} lexical rules; no image inference'})

    def __init__(self,mapping=None):
        self.mapping=mapping or CanonicalMapping()
        groups=defaultdict(set)
        for row in self.mapping.category_rows:
            name=row['canonical_group'].strip()
            # Standalone skin is not a uniquely interpretable seller product claim.
            # M4-NLP-001 explicitly held such titles before this integration test.
            if name.casefold()=='skin':continue
            groups[name].add(row['master_5'])
        self.groups=dict(groups)
        self.lexicon={name:[name] for name in sorted(groups)}
        self.title_rules,self.title_targets=build_title_rules(self.mapping)

    def extract(self,listing_input):
        base=super().extract(listing_input)
        title=listing_input.seller_title;normalized,positions=normalize_with_mapping(title)
        groups=find_all_matches(normalized,self.lexicon)
        explicit=find_all_matches(normalized,self.title_rules)
        # "tie dye" is a pattern description, not a necktie claim.
        explicit=[(name,start,end) for name,start,end in explicit
                  if not (name=='Ties' and normalized[start:end]=='tie' and
                          normalized[end:].replace('-', ' ').lstrip().startswith('dye'))]
        if explicit:
            return self._extract_explicit(base,title,normalized,positions,groups,explicit)
        if not groups:return base
        candidates=[(self.groups[name],start,end) for name,start,end in groups]
        # The longest exact catalog phrase has precedence over a shorter alias inside
        # that phrase. Disjoint M1 aliases still participate in ambiguity detection.
        for label,start,end in find_all_matches(normalized,clothes_lexicon):
            if any(start>=gs and end<=ge for _,gs,ge in groups):continue
            value,error=self.mapping.resolve(label,'type')
            candidates.append(({value} if value and not error else set(),start,end))
        values=set().union(*(c[0] for c in candidates))
        flags=[f for f in base.extraction_flags if f not in {'TYPE_AMBIGUOUS','TYPE_UNMAPPED'}]
        spans=[s for s in base.source_spans if s.attribute!=AttributeName.PRODUCT_TYPE]
        value=None
        if len(values)>1 or any(len(c[0])>1 for c in candidates):flags.append('TYPE_AMBIGUOUS')
        elif any(not c[0] for c in candidates) or len(values)!=1:flags.append('TYPE_UNMAPPED')
        else:
            value=next(iter(values));flags.append('TYPE_CATALOG_GROUP')
            for start,end in sorted({(s,e) for _,s,e in candidates}):
                a,b=positions[start][0],positions[end-1][1]
                spans.append(SourceSpan(attribute=AttributeName.PRODUCT_TYPE,text=title[a:b],start=a,end=b,source_field=SourceField.TITLE))
        return TextClaims.model_validate({**base.model_dump(),'claimed_type':value,'source_spans':spans,'extraction_flags':sorted(set(flags)),'provider_meta':self.meta})

    def _extract_explicit(self,base,title,normalized,positions,groups,explicit):
        # Exact semantic rule wins only on overlapping words. Other product claims
        # participate independently; conflicting classes remain uncertain.
        candidates=[(self.title_targets[name],start,end,0) for name,start,end in explicit]
        candidates += [(self.groups[name],start,end,1) for name,start,end in groups]
        for label,start,end in find_all_matches(normalized,clothes_lexicon):
            value,error=self.mapping.resolve(label,'type')
            candidates.append(({value} if value and not error else set(),start,end,2))
        selected=[]
        for values,start,end,priority in sorted(candidates,key=lambda x:(-(x[2]-x[1]),x[3],x[1],x[2])):
            if any(start<e and end>s for _,s,e,_ in selected):continue
            selected.append((values,start,end,priority))
        values=set().union(*(c[0] for c in selected))
        flags=[f for f in base.extraction_flags if f not in {'TYPE_AMBIGUOUS','TYPE_UNMAPPED'}]
        flags.append('TYPE_TITLE_TAXONOMY_V1')
        spans=[s for s in base.source_spans if s.attribute!=AttributeName.PRODUCT_TYPE]
        value=None
        if len(values)>1 or any(len(c[0])>1 for c in selected):flags.append('TYPE_AMBIGUOUS')
        elif any(not c[0] for c in selected) or len(values)!=1:flags.append('TYPE_UNMAPPED')
        else:
            value=next(iter(values))
            for start,end in sorted({(s,e) for _,s,e,_ in selected}):
                a,b=positions[start][0],positions[end-1][1]
                spans.append(SourceSpan(attribute=AttributeName.PRODUCT_TYPE,text=title[a:b],start=a,end=b,source_field=SourceField.TITLE))
        return TextClaims.model_validate({**base.model_dump(),'claimed_type':value,'source_spans':spans,'extraction_flags':sorted(set(flags)),'provider_meta':self.meta})
