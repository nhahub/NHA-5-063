"""Day 6 comparison-boundary adapter backed by M2's original CSV mappings.

No product IDs, dataset titles, labels from individual split rows or predictions are
used to extract seller claims. Conflicting detailed mappings are not resolved by
frequency, source order, or visual evidence. The latter would leak the answer.
"""
from __future__ import annotations

import csv
import hashlib
import re
from collections import Counter, defaultdict
from pathlib import Path

from ..enums import AttributeName, PredictionState, MismatchStatus, Severity
from ..schemas import TextClaims, VisualEvidence, MismatchReport, MismatchFinding
from .real_mismatch_nlp import RealMismatchProvider, CONFIDENCE_THRESHOLD

MAPPING_DIR = Path(__file__).resolve().parents[2] / 'data/mapping'
EXPECTED_CATEGORIES = frozenset({'apparel', 'footwear', 'accessories', 'personal care', 'other'})
# Lexical normalization only: every target must exist in the supplied table.
ARTICLE_ALIASES = {'dress': 'dresses', 'shirt': 'shirts', 'tshirt': 'tshirts',
                   't shirt': 'tshirts', 'pants': 'trousers', 'trouser': 'trousers',
                   'jacket': 'jackets', 'skirt': 'skirts', 'watch': 'watches',
                   'free gift': 'free gifts', 'sneakers': 'sports shoes'}
SUBCATEGORY_ALIASES = {'shoe': 'shoes', 'shoes': 'shoes', 'bag': 'bags', 'bags': 'bags'}


def key(s: str) -> str:
    return ' '.join(s.casefold().replace('-', ' ').split())


def _detail_flag(attr: str, original: str) -> str | None:
    token = re.sub('[^A-Z0-9]+', '_', original.upper()).strip('_')
    return ('DETAIL_' + attr.upper() + '_' + token)[:64] if token else None


class CanonicalMapping:
    def __init__(self, path=None):
        path = Path(path or MAPPING_DIR)
        def rows(name):
            with (path / name).open(encoding='utf-8-sig', newline='') as f:
                return list(csv.DictReader(f))
        self.types = defaultdict(set)
        self.colors = defaultdict(set)
        target_rows = rows('target_labels.csv')
        self.class_order = tuple(r['label'] for r in sorted(target_rows, key=lambda x: int(x['label_id'])))
        if len(target_rows) != 5 or sorted(int(r['label_id']) for r in target_rows) != list(range(5)):
            raise ValueError('Invalid master_5 class indices')
        self.categories = frozenset(self.class_order)
        if self.categories != EXPECTED_CATEGORIES:
            raise ValueError('Unexpected master_5 vocabulary')
        self.category_rows = rows('category_mapping.csv')
        subcats = defaultdict(set)
        self.composite = defaultdict(set)
        for r in self.category_rows:
            k, v = key(r['articleType']), r['master_5']
            if not k or v not in self.categories:
                raise ValueError('Invalid category mapping definition')
            self.types[k].add(v)
            subcats[key(r['subCategory'])].add(v)
            self.composite[(k, key(r['subCategory']), key(r['masterCategory']))].add((v, r['canonical_group']))
        # Master categories are authoritative at their own classification level.
        for r in rows('master_category_mapping.csv'):
            if r['master_5'] not in self.categories:
                raise ValueError('Invalid master category mapping definition')
            self.types[key(r['original_master_category'])].add(r['master_5'])
        for c in self.categories:
            self.types[key(c)].add(c)
        for alias, target in ARTICLE_ALIASES.items():
            if key(target) not in self.types:
                raise ValueError(f'Absent alias target: {target}')
            self.types[alias].update(self.types[key(target)])
        for alias, target in SUBCATEGORY_ALIASES.items():
            if target not in subcats:
                raise ValueError(f'Absent subcategory alias target: {target}')
            self.types[alias].update(subcats[target])
        self.color_rows = rows('colour_mapping.csv')
        for r in self.color_rows:
            if not key(r['original_colour']) or not r['colour_family']:
                raise ValueError('Invalid color mapping definition')
            self.colors[key(r['original_colour'])].add(r['colour_family'])
            self.colors[key(r['colour_family'])].add(r['colour_family'])
        self.color_families = frozenset(r['colour_family'] for r in self.color_rows)
        # Version both the actual files and the adapter alias table.
        source = b''.join(p.name.encode() + b'\0' + p.read_bytes() for p in sorted(path.glob('*.csv')))
        self.version = hashlib.sha256(source + repr((ARTICLE_ALIASES, SUBCATEGORY_ALIASES)).encode()).hexdigest()[:12]
        self.diagnostics = {
            'version': self.version,
            'categories': sorted(self.categories), 'color_families': sorted(self.color_families),
            'ambiguous_type_keys': {k: sorted(v) for k,v in sorted(self.types.items()) if len(v) > 1},
            'ambiguous_color_keys': {k: sorted(v) for k,v in sorted(self.colors.items()) if len(v) > 1},
            'composite_conflicts': {'|'.join(k): sorted(v) for k,v in sorted(self.composite.items()) if len(v) > 1},
            'duplicate_category_rows': sum(n-1 for n in Counter(tuple(r.items()) for r in self.category_rows).values()),
            'duplicate_color_rows': sum(n-1 for n in Counter(tuple(r.items()) for r in self.color_rows).values()),
        }

    def resolve(self, value: str | None, attr: str) -> tuple[str | None, str | None]:
        if attr not in ('type', 'color'):
            raise ValueError('Unknown attribute')
        if value is None:
            return None, None
        values = (self.types if attr == 'type' else self.colors).get(key(value), set())
        if len(values) != 1:
            return None, 'AMBIGUOUS' if values else 'UNMAPPED'
        val = next(iter(values))
        if attr == 'color' and val in {'unknown', 'multi'}:
            return None, 'AMBIGUOUS' if val == 'multi' else 'UNMAPPED'
        return val, None

    def normalize(self, visual: VisualEvidence, text: TextClaims) -> tuple[VisualEvidence, TextClaims]:
        vd, td = visual.model_dump(), text.model_dump()
        for attr in ('type', 'color'):
            p, c = 'predicted_'+attr, 'claimed_'+attr
            value, error = self.resolve(vd[p], attr)
            if error:
                if vd[p] and (flag := _detail_flag(attr, vd[p])):
                    vd['image_flags'].append(flag)
                vd.update({p: None, attr+'_state': PredictionState.UNKNOWN, attr+'_confidence': None})
                vd['image_flags'].append(f'{attr.upper()}_{error}')
                if attr == 'type' and error == 'UNMAPPED':
                    vd['image_flags'].append('UNSUPPORTED_PRODUCT_TYPE')
            else:
                if value != vd[p] and vd[p] and (flag := _detail_flag(attr, vd[p])):
                    vd['image_flags'].append(flag)
                vd[p] = value
            value, error = self.resolve(td[c], attr)
            if error:
                # Single extracted detail is retained, flagged as NOT canonical.
                # Keeping it non-null preserves its original SourceSpan under the existing schema.
                td['extraction_flags'].append(f'{attr.upper()}_{error}')
            else:
                if value != td[c] and td[c] and (flag := _detail_flag(attr, td[c])):
                    td['extraction_flags'].append(flag)
                td[c] = value
        vd['image_flags'] = sorted(set(vd['image_flags']))
        td['extraction_flags'] = sorted(set(td['extraction_flags']))
        return VisualEvidence.model_validate(vd), TextClaims.model_validate(td)


class CanonicalMismatchProvider(RealMismatchProvider):
    """Use M1's actual comparator, with canonicalization and safety guards."""
    meta = RealMismatchProvider.meta.model_copy(update={"note": "M1 deterministic rules with M2 canonical mapping; confidence threshold provisional"})

    def __init__(self, mapping=None, type_threshold=CONFIDENCE_THRESHOLD, color_threshold=CONFIDENCE_THRESHOLD, cross_master_severity=Severity.MAJOR):
        super().__init__(type_threshold, color_threshold)
        self.mapping = mapping or CanonicalMapping()
        self.cross_master_severity = Severity(cross_master_severity)
        if self.cross_master_severity not in (Severity.MAJOR, Severity.CRITICAL):
            raise ValueError('Cross-master severity must be MAJOR or CRITICAL')
        self.rule_suffix = ''
        if (type_threshold, color_threshold, self.cross_master_severity) != (CONFIDENCE_THRESHOLD, CONFIDENCE_THRESHOLD, Severity.MAJOR):
            encoded = f'{type_threshold!r}|{color_threshold!r}|{self.cross_master_severity.value}'
            self.rule_suffix = '-' + hashlib.sha256(encoded.encode()).hexdigest()[:10]

    def compare_prepared(self, v: VisualEvidence, t: TextClaims) -> MismatchReport:
        result = super().compare(v, t)
        findings = []
        for f in result.attributes:
            attr = 'type' if f.name == AttributeName.PRODUCT_TYPE else 'color'
            uncertain = any(x in t.extraction_flags for x in (attr.upper()+'_AMBIGUOUS', attr.upper()+'_UNMAPPED'))
            state = getattr(v, attr+'_state')
            conf = getattr(v, attr+'_confidence')
            if state == PredictionState.UNAVAILABLE:
                reason = 'PROVIDER_FAILURE'
            elif attr == 'type' and {'UNSUPPORTED_CATEGORY', 'UNSUPPORTED_PRODUCT_TYPE'} & set(v.image_flags):
                reason = 'UNSUPPORTED_CATEGORY'
            elif attr == 'type' and 'CLIP_SCOPE_DISAGREEMENT' in v.image_flags:
                reason = 'IMAGE_SCOPE_DISAGREEMENT'
            elif uncertain:
                reason = 'TEXT_CLAIM_UNCERTAIN'
            elif state != PredictionState.PREDICTED:
                reason = 'IMAGE_PREDICTION_UNKNOWN'
            elif conf is None or conf < (self.type_threshold if attr == 'type' else self.color_threshold) or 'LOW_CONFIDENCE_'+attr.upper() in v.image_flags:
                reason = 'LOW_CONFIDENCE'
            else:
                reason = None
            if reason:
                f = MismatchFinding(name=f.name, status=MismatchStatus.UNDETERMINED, severity=Severity.UNKNOWN,
                                    reason_code=reason, image_value=f.image_value, text_value=f.text_value,
                                    confidence=f.confidence)
            elif attr == 'type' and f.status == MismatchStatus.MISMATCH:
                f = MismatchFinding.model_validate({**f.model_dump(), 'severity': self.cross_master_severity})
            findings.append(f)
        return MismatchReport(listing_id=t.listing_id, attributes=findings,
                              rule_version='day6-'+self.mapping.version+self.rule_suffix+'-scope2', provider_meta=self.meta)

    def compare(self, visual_evidence: VisualEvidence, text_claims: TextClaims) -> MismatchReport:
        return self.compare_prepared(*self.mapping.normalize(visual_evidence, text_claims))
