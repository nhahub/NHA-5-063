"""Localization tests: translation must not change seller content or assessment data."""
import re
from copy import deepcopy
import pytest
from smartlisting_ui import components as ui
from smartlisting_ui.i18n import t, set_language, language, localize_html, question_language
from smartlisting_ui.models import ListingInfo, parse_assess
from smartlisting_ui.seller_guide import recommend, seller_rows, seller_notes
from smartlisting_ui.conversational_agent import answer_question
from smartlisting_ui.quality import report_html, report_bytes, quality_score
from conftest import finding, assess_payload

@pytest.fixture(autouse=True)
def reset_locale():
    set_language('en')
    yield
    set_language('en')


def result_for_red_shirt():
    payload = assess_payload([
        finding('PRODUCT_TYPE','MATCH','TYPE_MATCH',image='apparel',text='apparel'),
        finding('COLOR','MISMATCH','COLOR_CONFLICT','MAJOR',image='red',text='blue')],
        fixes=[{'suggestion_id':'SUG-AR','field':'COLOR','original_text':'تيشيرت أزرق','proposed_text':'تيشيرت أحمر','reason_code':'COLOR_CONFLICT','template_id':'T1'}],
        views=[{'suggestion_id':'SUG-AR','kind':'REPLACEMENT','explanation':'Colour word replaced.'}])
    return parse_assess(payload, ListingInfo('LST-AR','تيشيرت أزرق','وصف المنتج','apparel'))


def test_english_default_and_arabic_switch():
    assert language()=='en'
    assert t('Product details')=='Product details'
    set_language('ar')
    assert t('Product details')=='بيانات المنتج'
    assert t('apparel')=='ملابس'
    set_language('en')
    assert t('Product details')=='Product details'


def test_question_language_independent_of_ui():
    set_language('ar')
    assert question_language('What is my score?')=='en'
    set_language('en')
    assert question_language('ليه اللون مش مطابق للصورة؟')=='ar'
    assert question_language('لون Blue')=='ar'


def test_red_shirt_recommendation_and_score_keep_original_facts():
    r=result_for_red_shirt()
    snapshot=deepcopy(r)
    advice=recommend(r)
    assert t(advice.explanation,'ar')=='تشير الصورة إلى أحمر، بينما يذكر العنوان أزرق. تحقق من المعلومة الصحيحة.'
    markup=localize_html(ui.comparison(seller_rows(r),seller_notes(r),seller=True),'ar')
    assert 'أحمر' in markup and 'أزرق' in markup and 'ملابس' in markup
    assert 'تحقق من الاختلاف' in markup and 'background:#c93238' in markup
    assert quality_score(r).lower==50 and r==snapshot
    assert r.suggestions[0].proposed_text=='تيشيرت أحمر'


def test_arabic_chat_answer_translates_grounded_evidence_not_title():
    r=result_for_red_shirt()
    answer=answer_question(r,'ليه اللون مش مطابق للصورة؟',llm=False)
    assert answer['intent']=='color'
    localized=[t(s,'ar') for s in answer['sentences']]
    assert localized==['تشير الصورة إلى أحمر. يذكر عنوانك أزرق.','تحقق من اللون الفعلي للمنتج قبل تغيير العنوان.']
    fix=answer_question(r,'صحح العنوان',llm=False)
    assert fix['suggested_title']=='تيشيرت أحمر'
    assert 'راجع العنوان المقترح' in t(fix['sentences'][0],'ar')

@pytest.mark.parametrize('text,expected',[
    ('2 of 2 details checked with enough evidence','تم فحص 2 من 2 من التفاصيل بأدلة كافية'),
    ('1 agree · 1 differ · 0 need confirmation','1 متطابق · 1 مختلف · 0 بحاجة إلى تأكيد'),
    ('Your current consistency score is 50/100: 1 detail agrees and 1 differs.','درجة الاتساق الحالية 50/100: 1 متطابق و1 مختلف.'),
    ('The check is incomplete: 1 detail agrees, 0 differ, and 1 needs confirmation. The possible consistency score is 50–100/100.','الفحص غير مكتمل: 1 متطابق، 0 مختلف، و1 يحتاج إلى تأكيد. نطاق الاتساق المحتمل 50–100/100.'),
    ('The consistency score improved by 50 points.','درجة الاتساق ارتفعت بمقدار 50 نقطة.'),
    ('Check color, Confirm details','تحقق من اللون، أكد التفاصيل'),
])
def test_computed_templates(text,expected):
    assert t(text,'ar')==expected


def test_seller_text_is_verbatim_even_if_identical_to_translation_key():
    html=ui.listing_card(image_uri=None,image_name=None,title='Blue',description='Title',category='Apparel')
    localized=localize_html(html,'ar')
    assert '<dd data-sl-verbatim>Blue</dd>' in localized
    assert '<dd data-sl-verbatim>Title</dd>' in localized
    assert '<dd>ملابس</dd>' in localized
    assert 'بيانات المنتج المُرسلة' in localized
    assert localize_html(html,'en')==html
    assert 'Blue' in localize_html(ui.original_pane('Blue','Red'),'ar')
    assert '<div class="title">Blue</div>' in localize_html(ui.queue_row('Blue','L1','Resolved','success','None','Check color','2026'),'ar')


def test_escaping_and_markup_safety():
    html=ui.listing_card(image_uri=None,image_name=None,title='<script>alert(1)</script>',description='Red & Blue',category='Apparel')
    localized=localize_html(html,'ar')
    assert '<script>' not in localized and '&lt;script&gt;' in localized
    assert 'Red &amp; Blue' in localized


def test_reports_follow_selected_language_and_json_audit_is_unchanged():
    r=result_for_red_shirt(); history={'decisions':[{'choice':'EDIT','suggestion_id':'SUG-AR','edited_text':'Blue'}]}
    audit=report_bytes(r,history)
    en=report_html(r,history).decode('utf-8')
    ar=report_html(r,history,locale='ar').decode('utf-8')
    assert '<html lang="ar" dir="rtl">' in ar
    assert 'تقرير الجودة' in ar and 'نوع المنتج واللون: 50/100' in ar
    assert '<h2 data-sl-verbatim>تيشيرت أزرق</h2>' in ar
    assert '<span data-sl-verbatim>Blue</span>' in ar
    assert '<html lang="en">' in en and 'Saved an edit: Blue' in en
    set_language('ar'); assert report_bytes(r,history)==audit
