# SmartListing Copilot — Bilingual UI update

**Base release:** `SmartListing_Submission_Review_Lifecycle.zip` (777 packaged file hashes in the original manifest).

## What changed

- English / العربية session-scoped language selector in the main interface; English is the default.
- Arabic presentation for the seller's product form, analysis progress, summary and recommendations, attribute comparison, correction and reassessment controls, review queue, analytics and HTML quality report.
- Arabic right-to-left layout, English left-to-right layout, bidirectional text handling for original seller titles and descriptions, and existing color swatches and visual identity retained.
- Ask Copilot uses the existing grounded answer assembly and policy checks. Display localization translates approved sentences and evidence templates into Arabic when the question contains Arabic script, and English when the question is in English. This does not require Ollama or CLIP. It does not replace the original routing or change what the assistant is allowed to do.
- Arabic and English HTML quality reports are generated from the same saved evidence. The selected display language controls the downloaded report. The technical JSON audit remains unchanged.
- Locale strings are in `frontend/smartlisting_ui/ar.tsv`; presentation helpers and RTL CSS are in `frontend/smartlisting_ui/i18n.py`.

## Unchanged

No backend source, API contract, ML checkpoint, thresholds, training data, CLIP weights, Ollama model, requirements file, SQLite migration, or launcher is modified. Canonical category codes, assessment facts, scores, decision actions and original/proposed seller text are preserved. No additional package is required for this patch.

## Verification

- Python syntax compilation passed for the patched frontend.
- 121 existing frontend tests and 13 new localization tests passed (134 total) in the build environment with `tests/test_flow.py` excluded because Streamlit was not installed there.
- The original Streamlit flow tests plus two new language-switch tests remain in `frontend/tests/test_flow.py` and require local execution. Browser rendering, responsiveness, widget state preservation and end-to-end live model integration still need local acceptance.
- Language support uses a finite translation catalog and explicit evidence templates. Unexpected backend messages, native Streamlit file-uploader text, internal diagnostic values, identifiers and technical audit content may remain in English; no unverified general-purpose translation service is added. Arabic input and NLP coverage are unchanged.

## Local acceptance

1. Run `python verify_bundle.py` in the project root.
2. Start the existing launcher: `py -3.11 run_live_demo.py`. As before, each launch creates an isolated demo database.
3. Open `http://127.0.0.1:8502`. Switch English → العربية → English, first with a draft and again on results. Check that the selected category, image, original title and score stay the same.
4. Use a photo of a red T-shirt with title `تيشيرت أزرق`, description `تيشيرت كاجوال` and category Apparel / ملابس. If the vision model confirms red, verify that the localized evidence shows red vs blue, the original Arabic title remains unchanged and the proposed correction is displayed verbatim.
5. Ask `ليه اللون مش مطابق للصورة؟` and `What is my score?`. Verify the displayed answers follow the question language and the saved evidence. Repeat with `--no-llm` if desired.
6. Accept or edit the suggestion, reassess, inspect the queue and analytics, and download an HTML report in each language. Open both reports in a browser. Verify that records, wording and scores agree.
7. Optional local regression suite, using the existing environments: `cd frontend` then `.\.venv\Scripts\python.exe -m pytest -q` if pytest is already installed in that environment. Alternatively use the backend Python environment if it contains both pytest and the frontend dependencies.

## عربي

تحديث عرض فقط للنسخة النهائية: اختيار اللغة، واجهة عربية باتجاه من اليمين إلى اليسار، عرض نتائج التحليل والتوصيات والتصحيحات والإحصائيات والتقارير بالعربية، مع الحفاظ على بيانات المنتج والقرارات الأصلية. ردود المساعد الموثقة تُعرض بلغة السؤال دون تغيير مسار الاستدلال أو صلاحياته. لا يتطلب تنزيل نماذج أو مكتبات إضافية. بعض رسائل Streamlit الأصلية والتشخيصات الفنية قد تبقى بالإنجليزية. يُنصح بإكمال اختبار المتصفح والتشغيل المحلي قبل استخدام التحديث في المناقشة.
