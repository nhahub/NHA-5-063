"""Presentation-only localization. Canonical values, API data and user text are unchanged."""
from contextvars import ContextVar
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re

LANG_KEY = 'sl_display_language'
_locale = ContextVar('sl_locale', default='en')
AR = dict(line.split('\t', 1) for line in Path(__file__).with_name('ar.tsv').read_text(encoding='utf-8').splitlines() if '\t' in line)
_VALUES = {k.casefold(): AR[k] for k in ('Accessories','Apparel','Footwear','Personal care','Other','Black','White','Grey / silver','Blue','Brown','Beige / nude','Red','Pink','Purple','Green','Yellow','Orange','Gold','Multicolor')}
_VALUES.update({'another value':'قيمة أخرى','something different':'قيمة مختلفة','product type':'نوع المنتج','color':'اللون'})


def set_language(locale):
    _locale.set('ar' if locale == 'ar' else 'en')


def language():
    return _locale.get()


def question_language(question):
    # Arabic-script questions receive Arabic explanations even in the English UI.
    if re.search(r'[\u0621-\u064A\u066E-\u06D3]', question):
        return 'ar'
    return 'en' if re.search(r'[A-Za-z]', question) else language()


def _value(text):
    if text.casefold() in _VALUES:
        return _VALUES[text.casefold()]
    return ' / '.join(_VALUES.get(x.strip().casefold(), x.strip()) for x in text.split(' / '))


def _translate(s):
    if s in AR: return AR[s]
    if s.casefold() in _VALUES: return _VALUES[s.casefold()]
    # Explicit, bounded templates for computed seller-facing evidence.
    patterns = [
        (r"Review: the title says (color|product type) '([^']+)', but the image evidence suggests '([^']+)'\. (?:Consider checking the product title|Please verify the product type)\.",lambda m:f'مراجعة: يذكر العنوان {_value(m[1])} «{_value(m[2])}»، بينما تشير الصورة إلى «{_value(m[3])}». تحقق من المنتج والعنوان.'),
        (r"Review: the title does not state a (color|product type); the image evidence suggests '([^']+)'\. Consider adding (?:the color|it) if appropriate\.",lambda m:f'مراجعة: لا يذكر العنوان {_value(m[1])}؛ وتشير الصورة إلى «{_value(m[2])}». أضف هذه المعلومة إن كانت مناسبة.'),
        (r'The photo suggests ([^.]+?), but (?:your |the )title says ([^.]+?)\.', lambda m:f'تشير الصورة إلى { _value(m[1]) }، بينما يذكر العنوان { _value(m[2]) }.'),
        (r'The photo suggests ([^.]+?)\.', lambda m:f'تشير الصورة إلى {_value(m[1])}.'),
        (r'Your title says ([^.]+?)\.', lambda m:f'يذكر عنوانك {_value(m[1])}.'),
        (r'The photo looks ([^.]+?), but the color is not confirmed\.', lambda m:f'تبدو الصورة بلون {_value(m[1])}، لكن اللون غير مؤكد.'),
        (r'The photo looks ([^.]+?)\.', lambda m:f'تبدو الصورة بلون {_value(m[1])}.'),
        (r'The likely color is ([^.]+?), but it is not confirmed\.', lambda m:f'اللون المرجح هو {_value(m[1])}، لكنه غير مؤكد.'),
        (r'Other readings suggest ([^.]+?)\.', lambda m:'تشير قراءات أخرى إلى '+ '، '.join(_value(x) for x in m[1].split(', '))+'.'),
        (r'Please confirm ([^.]+)', lambda m:f'يرجى تأكيد {_value(m[1])}'),
        (r'Several colors look possible: (.+?)\. Please confirm the actual product color\.',lambda m:f'توجد ألوان محتملة: {_value(m[1])}. يرجى تأكيد اللون الفعلي للمنتج.'),
        (r'Check the actual (product type|color) before making a change\.',lambda m:f'تحقق من {_value(m[1])} الفعلي قبل التعديل.'),
        (r'(\d+) agree · (\d+) differ · (\d+) need confirmation',lambda m:f'{m[1]} متطابق · {m[2]} مختلف · {m[3]} بحاجة إلى تأكيد'),
        (r'(\d+) of 2 details checked with enough evidence',lambda m:f'تم فحص {m[1]} من 2 من التفاصيل بأدلة كافية'),
        (r'Your current consistency score is (\d+)/100: (\d+) details? agrees? and (\d+) differs?\.',lambda m:f'درجة الاتساق الحالية {m[1]}/100: {m[2]} متطابق و{m[3]} مختلف.'),
        (r'The check is incomplete: (\d+) details? agrees?, (\d+) differs?, and (\d+) needs? confirmation\. The possible consistency score is ([\d–]+)/100\.',lambda m:f'الفحص غير مكتمل: {m[1]} متطابق، {m[2]} مختلف، و{m[3]} يحتاج إلى تأكيد. نطاق الاتساق المحتمل {m[4]}/100.'),
        (r'The recorded consistency score before the correction was (.+?); after the recheck it is (.+?)\.',lambda m:f'درجة الاتساق المسجلة قبل التصحيح {m[1]}؛ وبعد إعادة الفحص {m[2]}.'.replace(' (possible range)',' (نطاق محتمل)')),
        (r'The consistency score (improved|decreased) by (\d+) points\.',lambda m:f'درجة الاتساق {"ارتفعت" if m[1]=="improved" else "انخفضت"} بمقدار {m[2]} نقطة.'),
        (r'(\d+) / (\d+) characters',lambda m:f'{m[1]} / {m[2]} حرفًا'),
        (r'Keep the (title|description) under (\d+) characters\.',lambda m:f'اجعل {"العنوان" if m[1]=="title" else "الوصف"} أقل من {m[2]} حرفًا.'),
        (r'Complete the (\d+) required fields highlighted above\.',lambda m:f'أكمل الحقول المطلوبة الموضحة أعلاه ({m[1]}).'),
        (r'Sample (\d+) of (\d+) loaded\.',lambda m:f'تم تحميل المثال {m[1]} من {m[2]}.'),
        (r'Showing (\d+)–(\d+) of (\d+)( · search is limited to this page)?',lambda m:f'عرض {m[1]}–{m[2]} من {m[3]}'+(' · البحث يقتصر على هذه الصفحة' if m[4] else '')),
        (r'Aggregate type & color consistency: ([\d.–]+)/100 \(equal weight per attribute; unresolved evidence forms the range\)\.',lambda m:f'اتساق النوع واللون الإجمالي: {m[1]}/100 (وزن متساوٍ لكل سمة؛ الأدلة غير المحسومة تحدد النطاق).'),
        (r'Corrected: (.+) · Consistency: ([\d–]+) → (\d+)/100 · Original retained',lambda m:f'التصحيح: {m[1]} · الاتساق: {m[2]} ← {m[3]}/100 · تم الاحتفاظ بالأصل'),
        (r'Accepted wording: “(.*)”\. Nothing was published and your original listing is unchanged\.',lambda m:f'الصياغة المقبولة: «{m[1]}». لم يُنشر أي شيء، وبقي الأصل دون تغيير.'),
        (r'Your wording: “(.*)”\. Nothing was published and your original listing is unchanged\.',lambda m:f'صياغتك: «{m[1]}». لم يُنشر أي شيء، وبقي الأصل دون تغيير.'),
        (r'(\d+) suggestion decisions? recorded for (.+)\.',lambda m:f'تم تسجيل {m[1]} من قرارات الاقتراح للمنتج {m[2]}.'),
        (r'No suggestion decisions were recorded for (.+)\.',lambda m:f'لم تُسجل قرارات اقتراح للمنتج {m[1]}.'),
        (r'The analysis service could not be reached( at .+?)?\. Check that it is running, then try again\.',lambda m:'تعذر الاتصال بخدمة التحليل'+(' ('+m[1][4:]+')' if m[1] else '')+'. تأكد من تشغيلها ثم أعد المحاولة.'),
    ]
    for pat, fn in patterns:
        match = re.fullmatch(pat,s)
        if match: return fn(match)
    # Composite guidance comprises approved, independently translatable sentences.
    parts = re.split(r'(?<=\.)\s+(?=[A-Z])',s)
    if len(parts)>1:
        return ' '.join(_translate(p) for p in parts)
    for prefix in ('Next step:', 'Severity:', 'Current title:', 'Listing:', 'Before:', 'After:', 'Product type & color:'):
        if s.startswith(prefix):
            suffix = s[len(prefix):]
            if prefix == 'Product type & color:': suffix = t(suffix, 'ar')
            return AR.get(prefix, AR.get(prefix[:-1],prefix[:-1])+':')+suffix
    # Queue reason lists only; avoid changing unknown text.
    if ', ' in s and all(x in AR for x in s.split(', ')):
        return '، '.join(AR[x] for x in s.split(', '))
    return s


def t(value, locale=None):
    if (locale or language()) != 'ar' or not isinstance(value,str): return value
    stripped=value.strip()
    if not stripped: return value
    return value[:len(value)-len(value.lstrip())]+_translate(stripped)+value[len(value.rstrip()):]


class _Markup(HTMLParser):
    """Translate only display text. Explicit verbatim islands protect seller content."""
    _void={'area','base','br','col','embed','hr','img','input','link','meta','param','source','track','wbr'}
    def __init__(self):
        super().__init__(convert_charrefs=True); self.parts=[]; self.stack=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs); protected=(bool(self.stack and self.stack[-1][1]) or 'data-sl-verbatim' in a or tag in ('style','script','svg','code') or bool(set((a.get('class') or '').split()) & {'fname','name','title'}) or ('sl-box' in (a.get('class') or '').split() and 'sl-review-note' not in (a.get('class') or '').split()))
        raw=self.get_starttag_text()
        if not protected:
            raw=re.sub(r'(aria-label|alt)="([^"]*)"',lambda m:m[1]+'="'+escape(t(m[2],'ar'),quote=True)+'"',raw)
        self.parts.append(raw)
        if tag not in self._void: self.stack.append((tag,protected))
    def handle_startendtag(self,tag,attrs): self.parts.append(self.get_starttag_text())
    def handle_endtag(self,tag):
        self.parts.append(f'</{tag}>')
        for i in range(len(self.stack)-1,-1,-1):
            if self.stack[i][0]==tag: del self.stack[i:]; break
    def handle_data(self,data):
        if self.stack and self.stack[-1][0] in ('style','script'): self.parts.append(data); return
        self.parts.append(escape(data if self.stack and self.stack[-1][1] else t(data,'ar'),quote=False))
    def handle_comment(self,data): self.parts.append('<!--'+data+'-->')
    def handle_decl(self,decl): self.parts.append('<!'+decl+'>')


def localize_html(markup, locale=None):
    if (locale or language())!='ar': return markup
    p=_Markup(); p.feed(markup); p.close(); return ''.join(p.parts)


RTL_CSS = '''<style>
.stApp [data-testid="stMainBlockContainer"] {direction:rtl;text-align:start;font-family:Tahoma,"Segoe UI",Arial,sans-serif;}
.stApp [data-testid="stMainBlockContainer"] :is(h1,h2,h3,p,label,button,textarea,input,th,td){text-align:start;}
.stApp [data-testid="stMainBlockContainer"] :is(input,textarea){unicode-bidi:plaintext;}
.stApp [data-testid="stMainBlockContainer"] :is(.sl-brand,.sl-chips,.sl-stepper,.sl-header,.sl-kv,.sl-row){direction:rtl;}
.stApp [data-testid="stMainBlockContainer"] :is(.sl-brand-name,[data-testid="stMetricValue"],.sl-tile b){direction:ltr;unicode-bidi:isolate;}
.stApp [data-testid="stMainBlockContainer"] :is(.sl-box,.sl-kv dd,.sl-row .title,.fname,.name,[data-sl-verbatim]){unicode-bidi:plaintext;}
.stApp [data-testid="stMainBlockContainer"] .sl-table th{text-align:right;letter-spacing:normal;}
.stApp [data-testid="stMainBlockContainer"] :is(.sl-eyebrow,.sl-step,.sl-pane-label){letter-spacing:normal;}
.stApp [data-testid="stMainBlockContainer"] :is(pre,code){direction:ltr;text-align:left;}
.stApp [data-testid="stMainBlockContainer"] .sl-step{padding-inline:14px 6px;}
.stApp [data-testid="stMainBlockContainer"] .sl-hero h1{line-height:1.55;letter-spacing:normal;max-width:38ch;}
.stApp [data-testid="stMainBlockContainer"] :is(.sl-kv dt,.sl-pane-label,.sl-card-title){letter-spacing:normal;}
.stApp [data-testid="stMainBlockContainer"] :is(.sl-panel,.sl-hero,.sl-banner,.sl-guidance){line-height:1.65;}
.stApp [data-testid="stMainBlockContainer"] .st-key-sl_language_control{direction:ltr;}
</style>'''
