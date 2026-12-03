"""SmartListing Copilot design tokens and fixed Light theme stylesheet.

The application intentionally uses a single Light theme. Streamlit's native
widgets are configured as Light in .streamlit/config.toml. ``run_script`` is
kept as a compatibility helper because screens.chrome uses it for accessible
field focus management; it does not perform theme detection or theme switching.
"""
from __future__ import annotations

import streamlit as st

from .icons import css as icon_css

LIGHT = {
    "bg": "#f4f5f2",
    "surface": "#ffffff",
    "surface-2": "#f8f9f6",
    "border": "#e1e4dd",
    "border-strong": "#c9cfc4",
    "text": "#1b241f",
    "text-muted": "#55615a",
    "text-faint": "#6f7a73",
    "primary": "#1f5c4d",
    "primary-hover": "#174a3e",
    "primary-contrast": "#ffffff",
    "primary-soft": "#e6f0ec",
    "focus": "#2c8a73",
    "success-bg": "#e8f3ed",
    "success-fg": "#1a5a42",
    "success-border": "#bddccb",
    "warning-bg": "#fffaec",
    "warning-fg": "#80520f",
    "warning-border": "#f0dba8",
    "danger-bg": "#fcecea",
    "danger-fg": "#a02922",
    "danger-border": "#f0c4be",
    "info-bg": "#e9f1fa",
    "info-fg": "#1d4d82",
    "info-border": "#bfd5ec",
    "neutral-bg": "#f0f2ee",
    "neutral-fg": "#4b564f",
    "neutral-border": "#d9ddd4",
    "mark-del": "#f9c9c4",
    "mark-add": "#c8e8d6",
    "shadow": "0 1px 2px rgba(20,32,26,.04), 0 6px 20px rgba(20,32,26,.05)",
}



def _vars(tokens: dict[str, str]) -> str:
    return "".join(f"--sl-{k}:{v};" for k, v in tokens.items())


_BASE_CSS = """
:root{--sl-radius:14px;--sl-radius-sm:10px;color-scheme:light!important;accent-color:var(--sl-primary)}

html,body,.stApp{background:var(--sl-bg)!important;color:var(--sl-text)}
[data-testid="stHeader"]{background:transparent!important}
[data-testid="stMainBlockContainer"],.block-container{max-width:1040px!important;padding:1.1rem 1.1rem 4.5rem!important}
[data-testid="stToolbar"]{visibility:visible}
footer{visibility:hidden}
.stApp a{color:var(--sl-primary)}

/* ---------- header ---------- */
.sl-header{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding:6px 0 14px}
.sl-brand{display:flex;align-items:center;gap:10px}
.sl-logo{display:grid;place-items:center;width:30px;height:30px;border-radius:9px;background:var(--sl-primary);color:var(--sl-primary-contrast)}
.sl-brand-name{font-weight:700;font-size:1.02rem;letter-spacing:-.01em}
.sl-brand-name span{font-weight:400;color:var(--sl-text-muted)}
.sl-badge{display:inline-flex;align-items:center;gap:6px;padding:4px 11px;border-radius:999px;font-size:.76rem;font-weight:600;border:1px solid transparent}
.sl-dot{width:7px;height:7px;border-radius:50%;background:currentColor;flex:none}

/* ---------- tones ---------- */
.sl-tone-success{background:var(--sl-success-bg);color:var(--sl-success-fg);border-color:var(--sl-success-border)}
.sl-tone-warning{background:var(--sl-warning-bg);color:var(--sl-warning-fg);border-color:var(--sl-warning-border)}
.sl-tone-danger{background:var(--sl-danger-bg);color:var(--sl-danger-fg);border-color:var(--sl-danger-border)}
.sl-tone-info{background:var(--sl-info-bg);color:var(--sl-info-fg);border-color:var(--sl-info-border)}
.sl-tone-neutral{background:var(--sl-neutral-bg);color:var(--sl-neutral-fg);border-color:var(--sl-neutral-border)}

/* ---------- stepper ---------- */
.stApp ol.sl-stepper{list-style:none;margin:2px 0 18px;padding:0!important;display:flex;flex-wrap:wrap;gap:8px}
.sl-step{display:inline-flex;align-items:center;gap:8px;padding:5px 14px 5px 6px;border-radius:999px;border:1px solid var(--sl-border);background:var(--sl-surface);font-size:.82rem;font-weight:500;color:var(--sl-text-muted)}
.sl-step-num{display:grid;place-items:center;width:22px;height:22px;border-radius:50%;background:var(--sl-neutral-bg);color:var(--sl-neutral-fg);font-size:.72rem;font-weight:700}
.sl-step.is-done .sl-step-num{background:var(--sl-primary-soft);color:var(--sl-primary)}
.sl-step.is-current{border-color:var(--sl-primary);color:var(--sl-text);font-weight:600}
.sl-step.is-current .sl-step-num{background:var(--sl-primary);color:var(--sl-primary-contrast)}

/* ---------- hero and copy ---------- */
.sl-eyebrow{font-size:.7rem;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:var(--sl-primary);margin:0 0 4px}
.sl-hero h1{font-size:clamp(1.55rem,3.4vw,2.05rem);line-height:1.15;letter-spacing:-.02em;font-weight:700;margin:0 0 8px;padding:0;max-width:30ch}
.sl-hero p{margin:0 0 18px;color:var(--sl-text-muted);max-width:60ch;font-size:.98rem}
.sl-card-title{font-size:1.06rem;font-weight:700;margin:0;letter-spacing:-.01em}
.sl-card-sub{font-size:.84rem;color:var(--sl-text-muted);margin:2px 0 0}
.sl-hint{font-size:.78rem;color:var(--sl-text-faint);margin:-4px 0 0}
.sl-error{display:flex;align-items:flex-start;gap:6px;font-size:.8rem;font-weight:500;color:var(--sl-danger-fg);margin:-2px 0 0}
.sl-error-summary{display:flex;align-items:center;gap:8px;padding:10px 14px;border-radius:var(--sl-radius-sm);font-size:.86rem;font-weight:500}
.sl-req{font-weight:400;font-size:.76rem;color:var(--sl-text-faint);margin-left:4px}

/* ---------- cards ---------- */
.stApp [class*="st-key-sl_card"]{background:var(--sl-surface);border:1px solid var(--sl-border);border-radius:var(--sl-radius);padding:1.4rem!important;box-shadow:var(--sl-shadow)}
.sl-panel{background:var(--sl-surface);border:1px solid var(--sl-border);border-radius:var(--sl-radius);padding:1.2rem 1.3rem;box-shadow:var(--sl-shadow)}
.sl-panel + .sl-panel{margin-top:1rem}
.sl-panel h2{font-size:1.02rem;font-weight:700;margin:0 0 .7rem;padding:0;letter-spacing:-.01em}

.stApp ol.sl-steps{list-style:none;margin:0;padding:0!important}
.sl-steps li{display:flex;gap:12px;padding:10px 0;border-bottom:1px solid var(--sl-border)}
.sl-steps li:last-child{border-bottom:0}
.sl-steps .n{display:grid;place-items:center;flex:none;width:22px;height:22px;border-radius:50%;background:var(--sl-primary-soft);color:var(--sl-primary);font-size:.72rem;font-weight:700;margin-top:1px}
.sl-steps strong{display:block;font-size:.88rem}
.sl-steps span.d{display:block;font-size:.8rem;color:var(--sl-text-muted)}
.sl-callout{margin-top:.8rem;padding:11px 14px;border-radius:var(--sl-radius-sm);font-size:.84rem}
.stApp ul.sl-bullets{margin:0;padding-left:1.1rem!important;font-size:.84rem;color:var(--sl-text-muted)}
.sl-bullets li{margin:.3rem 0}

/* ---------- seller guidance ---------- */
.sl-color-dot{display:inline-block;width:12px;height:12px;border-radius:50%;border:1px solid #6f7a7377;vertical-align:-2px;margin-right:5px;flex:none}
.sl-guidance{border-left:4px solid var(--sl-primary);padding:1rem 1.25rem}
.sl-guidance-content h2{font-size:1.2rem;margin:0 0 .45rem}
.sl-guidance-content p:not(.sl-eyebrow){color:var(--sl-text-muted);font-size:.92rem;margin:0 0 .65rem}
.sl-guidance-step{display:flex;flex-direction:column;gap:4px;padding-top:.7rem;border-top:1px solid var(--sl-border);font-size:.9rem}
.sl-guidance-step b{color:var(--sl-primary);font-size:.78rem}

/* ---------- image preview ---------- */
.sl-preview{display:flex;flex-direction:column;align-items:center;gap:8px;padding:14px;border:1px dashed var(--sl-border-strong);border-radius:var(--sl-radius-sm);background:var(--sl-surface-2)}
.sl-preview img{max-width:100%;max-height:220px;object-fit:contain;border-radius:8px;background:var(--sl-neutral-bg)}
.sl-preview .name{font-size:.78rem;color:var(--sl-text-muted);word-break:break-all;text-align:center}
.sl-preview.is-invalid{border-color:var(--sl-danger-fg);background:var(--sl-danger-bg)}

/* ---------- analysis ---------- */
.sl-analysis{background:var(--sl-surface);border:1px solid var(--sl-border);border-radius:var(--sl-radius);box-shadow:var(--sl-shadow);overflow:hidden;max-width:640px;margin:0 auto}
.sl-analysis-head{display:flex;gap:16px;align-items:center;padding:20px 22px;background:linear-gradient(180deg,var(--sl-primary-soft),transparent)}
.sl-thumb{position:relative;flex:none;width:76px;height:76px;border-radius:12px;overflow:hidden;background:var(--sl-neutral-bg);border:1px solid var(--sl-border)}
.sl-thumb img{width:100%;height:100%;object-fit:cover;display:block}
.sl-thumb::after{content:"";position:absolute;left:0;right:0;height:26px;top:-26px;background:linear-gradient(180deg,transparent,color-mix(in srgb,var(--sl-primary) 38%,transparent),transparent);animation:sl-scan 2.2s ease-in-out infinite}
.sl-analysis.is-done .sl-thumb::after{display:none}
@keyframes sl-scan{0%{top:-26px}100%{top:76px}}
.sl-analysis-head h2{font-size:1.25rem;margin:0;padding:0;letter-spacing:-.01em}
.sl-analysis-head p{margin:2px 0 8px;font-size:.84rem;color:var(--sl-text-muted)}
.sl-chips{display:flex;flex-wrap:wrap;gap:6px}
.sl-chip{display:inline-flex;gap:5px;align-items:center;padding:3px 10px;border-radius:999px;font-size:.74rem;background:var(--sl-surface);border:1px solid var(--sl-border);color:var(--sl-text-muted)}
.sl-chip b{color:var(--sl-text);font-weight:600}
.sl-analysis-body{padding:18px 22px 6px;border-top:1px solid var(--sl-border)}
.sl-progress-meta{display:flex;justify-content:space-between;font-size:.76rem;color:var(--sl-text-muted);margin-bottom:6px}
.sl-bar{height:6px;border-radius:99px;background:var(--sl-neutral-bg);overflow:hidden}
.sl-bar > i{display:block;height:100%;border-radius:99px;background:var(--sl-primary);transition:width .35s ease}
.stApp ol.sl-pipeline{list-style:none;margin:16px 0 8px;padding:0!important}
.sl-pipeline li{position:relative;display:flex;gap:12px;padding:0 0 16px}
.sl-pipeline li:not(:last-child)::before{content:"";position:absolute;left:10px;top:24px;bottom:2px;width:2px;background:var(--sl-border)}
.sl-pipeline li.is-done:not(:last-child)::before{background:var(--sl-primary)}
.sl-pipeline .dot{display:grid;place-items:center;flex:none;width:22px;height:22px;border-radius:50%;border:2px solid var(--sl-border-strong);background:var(--sl-surface);font-size:.7rem;font-weight:700;color:var(--sl-text-faint)}
.sl-pipeline li.is-done .dot{background:var(--sl-primary);border-color:var(--sl-primary);color:var(--sl-primary-contrast)}
.sl-pipeline li.is-active .dot{border-color:var(--sl-warning-fg);color:var(--sl-warning-fg)}
.sl-pipeline li.is-active .dot i{width:8px;height:8px;border-radius:50%;background:currentColor;animation:sl-pulse 1.2s ease-in-out infinite}
.sl-pipeline li.is-failed .dot{border-color:var(--sl-danger-fg);color:var(--sl-danger-fg)}
@keyframes sl-pulse{0%,100%{opacity:.35;transform:scale(.8)}50%{opacity:1;transform:scale(1)}}
.sl-pipeline .t{flex:1;min-width:0}
.sl-pipeline .t strong{display:block;font-size:.88rem}
.sl-pipeline .t span{display:block;font-size:.78rem;color:var(--sl-text-muted)}
.sl-pipeline li.is-wait .t strong{color:var(--sl-text-faint);font-weight:500}
.sl-pipeline .s{font-size:.74rem;font-weight:600;color:var(--sl-text-muted);white-space:nowrap}
.sl-pipeline li.is-done .s{color:var(--sl-primary)}
.sl-pipeline li.is-active .s{color:var(--sl-warning-fg)}
.sl-pipeline li.is-failed .s{color:var(--sl-danger-fg)}
.sl-analysis-foot{padding:0 22px 6px;font-size:.78rem;color:var(--sl-text-faint)}

/* ---------- result banner and tiles ---------- */
.sl-banner{display:flex;gap:16px;align-items:flex-start;padding:20px 22px;border-radius:var(--sl-radius);border-width:1px;border-style:solid;box-shadow:var(--sl-shadow)}
.sl-banner-icon{display:grid;place-items:center;flex:none;width:42px;height:42px;border-radius:11px;color:#fff}
.sl-banner.sl-tone-success .sl-banner-icon{background:var(--sl-success-fg)}
.sl-banner.sl-tone-warning .sl-banner-icon{background:var(--sl-warning-fg)}
.sl-banner.sl-tone-danger .sl-banner-icon{background:var(--sl-danger-fg)}
.sl-banner.sl-tone-info .sl-banner-icon{background:var(--sl-info-fg)}
.sl-banner-body{flex:1;min-width:0}
.sl-banner-top{display:flex;justify-content:space-between;gap:12px;align-items:flex-start;flex-wrap:wrap}
.sl-banner h2{font-size:1.4rem;margin:0;padding:0;letter-spacing:-.015em;line-height:1.2;color:var(--sl-text)}
.sl-banner p{margin:4px 0 12px;font-size:.9rem;color:var(--sl-text-muted)}
.sl-banner .sl-eyebrow{color:inherit;opacity:.85}
.sl-banner .sl-chip b{font-weight:600}

.sl-tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:14px 0 4px}
.sl-tile{background:var(--sl-surface);border:1px solid var(--sl-border);border-radius:var(--sl-radius-sm);padding:12px 16px}
.sl-tile b{display:block;font-size:1.65rem;line-height:1.15;font-weight:700;letter-spacing:-.02em}
.sl-tile span{display:block;margin-top:3px;font-size:.68rem;font-weight:600;letter-spacing:.07em;text-transform:uppercase;color:var(--sl-text-muted)}
.sl-tile.t-ok b{color:var(--sl-success-fg)}
.sl-tile.t-warn b{color:var(--sl-warning-fg)}
.sl-tile.t-info b{color:var(--sl-info-fg)}
@media (max-width:640px){.sl-tiles{grid-template-columns:repeat(2,1fr)}.sl-banner{padding:16px}.sl-analysis-head{padding:16px}}

/* ---------- listing + comparison ---------- */
.sl-listing img{width:100%;max-height:240px;object-fit:contain;border-radius:10px;background:var(--sl-surface-2);border:1px solid var(--sl-border);display:block;margin-bottom:6px}
.sl-listing .fname{font-size:.76rem;color:var(--sl-text-faint);word-break:break-all;margin-bottom:6px}
.sl-listing .noimg{display:grid;place-items:center;height:150px;border-radius:10px;background:var(--sl-neutral-bg);color:var(--sl-text-faint);font-size:.8rem;text-align:center;padding:12px;margin-bottom:6px}
.sl-panel dl,.sl-panel dd{margin:0;padding:0}
.sl-kv{margin:0;padding:10px 0;border-top:1px solid var(--sl-border)}
.sl-kv dt{font-size:.66rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--sl-text-faint);margin:0 0 3px}
.sl-kv dd{margin:0;font-size:.9rem;word-wrap:break-word;overflow-wrap:anywhere}
.sl-table-wrap{overflow-x:auto;border:1px solid var(--sl-border);border-radius:var(--sl-radius-sm)}
.sl-table{width:100%;border-collapse:collapse;font-size:.88rem;min-width:480px}
.sl-table th{background:var(--sl-surface-2);text-align:left;font-size:.66rem;letter-spacing:.08em;text-transform:uppercase;color:var(--sl-text-muted);font-weight:700;padding:9px 14px;border-bottom:1px solid var(--sl-border)}
.sl-table td{padding:12px 14px;border-bottom:1px solid var(--sl-border);vertical-align:top}
.sl-table tr:last-child td{border-bottom:0}
.sl-table td.attr{font-weight:700}
.sl-pill{display:inline-flex;align-items:center;gap:5px;padding:3px 10px;border-radius:999px;font-size:.8rem;font-weight:600;border:1px solid transparent}
.sl-pill.plain{background:var(--sl-primary-soft);color:var(--sl-primary)}
.sl-pill.muted{background:var(--sl-neutral-bg);color:var(--sl-neutral-fg)}
.sl-cell-note{display:block;margin-top:4px;font-size:.72rem;color:var(--sl-text-faint)}
.sl-notes{display:grid;gap:10px;margin-top:12px}
.sl-note{display:flex;gap:10px;align-items:flex-start;padding:11px 14px;border-radius:var(--sl-radius-sm);border-width:1px;border-style:solid;font-size:.84rem}
.sl-note-icon{display:grid;place-items:center;width:20px;height:20px;border-radius:50%;flex:none;margin-top:1px;background:currentColor}
.sl-note-icon svg{color:var(--sl-surface)}
.sl-note b{display:block;font-weight:700}
.sl-fine{font-size:.78rem;color:var(--sl-text-faint);margin:10px 0 0}
.sl-issue{margin-top:12px}

/* ---------- suggestion ---------- */
.sl-pane{border:1px solid var(--sl-border);border-radius:var(--sl-radius-sm);padding:14px;background:var(--sl-surface-2)}
.sl-pane.is-suggested{background:var(--sl-primary-soft);border-color:color-mix(in srgb,var(--sl-primary) 30%,var(--sl-border))}
.sl-pane-label{display:flex;align-items:center;gap:8px;font-size:.66rem;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:var(--sl-text-muted);margin-bottom:8px}
.sl-tag{padding:1px 8px;border-radius:99px;background:var(--sl-primary-soft);color:var(--sl-primary);font-size:.64rem;letter-spacing:.04em}
.sl-pane.is-suggested .sl-tag{background:var(--sl-surface)}
.sl-fieldname{font-size:.8rem;font-weight:600;margin:0 0 4px}
.sl-box{padding:10px 12px;border:1px solid var(--sl-border);border-radius:var(--sl-radius-sm);background:var(--sl-surface);font-size:.92rem;line-height:1.45;overflow-wrap:anywhere}
mark.sl-del,mark.sl-add{padding:0 4px;border-radius:4px;color:inherit;font-weight:600}
mark.sl-del{background:var(--sl-mark-del)}
mark.sl-add{background:var(--sl-mark-add)}
.sl-decided{display:flex;gap:10px;align-items:flex-start;padding:12px 14px;border-radius:var(--sl-radius-sm);font-size:.88rem}
.sl-decided b{display:block}

/* ---------- queue ---------- */
.sl-row{display:flex;gap:14px;justify-content:space-between;align-items:center;flex-wrap:wrap;padding:14px 0;border-bottom:1px solid var(--sl-border)}
.sl-row:last-child{border-bottom:0}
.sl-row .main{min-width:0;flex:1 1 320px}
.sl-row .title{font-weight:600;overflow-wrap:anywhere}
.sl-row .meta{font-size:.76rem;color:var(--sl-text-faint);margin-top:2px}
.sl-empty{text-align:center;padding:36px 12px;color:var(--sl-text-muted)}
.sl-empty b{display:block;color:var(--sl-text);font-size:1rem;margin-bottom:4px}

/* ---------- suggestion pane (right column) ---------- */
.stApp [class*="st-key-sl_pane_"]{background:var(--sl-primary-soft);border:1px solid color-mix(in srgb,var(--sl-primary) 30%,var(--sl-border));border-radius:var(--sl-radius-sm);padding:14px!important;gap:.4rem}
.stApp [class*="st-key-sl_pane_"] [data-testid="stWidgetLabel"] p{font-size:.8rem}

/* ---------- global surfaces and responsive SaaS layout ---------- */
.stApp [data-testid="stMain"], .stApp [data-testid="stMainBlockContainer"]{color:var(--sl-text)}
.stApp [data-testid="stVerticalBlockBorderWrapper"], .stApp [data-testid="stExpander"],
.stApp [data-testid="stPopover"] [data-testid="stPopoverBody"]{border-color:var(--sl-border)}
.stApp [data-baseweb="select"] > div, .stApp [data-baseweb="input"] > div,
.stApp [data-baseweb="textarea"] > div, .stApp [data-testid="stDateInput"] input,
.stApp [data-testid="stNumberInput"] input{background:var(--sl-surface)!important;color:var(--sl-text)!important;border-color:var(--sl-border-strong)!important}
.stApp [data-baseweb="popover"], .stApp [data-baseweb="menu"],
.stApp [role="listbox"], .stApp [role="option"]{background:var(--sl-surface)!important;color:var(--sl-text)!important}
.stApp [role="option"]:hover{background:var(--sl-primary-soft)!important}
.stApp [data-testid="stFileUploader"] small, .stApp [data-testid="stCaptionContainer"]{color:var(--sl-text-muted)}
.stApp [data-testid="stAlert"], .stApp [data-testid="stNotification"]{border-radius:var(--sl-radius-sm)}
.stApp [data-testid="stDataFrame"], .stApp [data-testid="stTable"]{border:1px solid var(--sl-border);border-radius:var(--sl-radius-sm);overflow:hidden}
.stApp [data-testid="stExpander"] summary{color:var(--sl-text)}
.stApp [data-testid="stSpinner"]{color:var(--sl-primary)}
.stApp hr{border-color:var(--sl-border)}
.stApp [data-testid="stHorizontalBlock"]{align-items:stretch}
@media (min-width: 1200px){[data-testid="stMainBlockContainer"],.block-container{max-width:1440px!important;padding-left:2.5rem!important;padding-right:2.5rem!important}}
@media (max-width: 900px){[data-testid="stMainBlockContainer"],.block-container{padding:1rem 1rem 3rem!important}.sl-banner{gap:12px}.sl-table{min-width:520px}}
@media (max-width: 640px){
 [data-testid="stMainBlockContainer"],.block-container{padding:.75rem .7rem 2.5rem!important}
 .sl-header{align-items:flex-start}.sl-brand-name{font-size:.95rem}.sl-badge{font-size:.68rem}
 .sl-hero h1{font-size:1.55rem}.sl-hero p{font-size:.9rem}
 .stApp [class*="st-key-sl_card"]{padding:1rem!important}
 .sl-banner{flex-direction:column;padding:14px}.sl-banner-icon{width:34px;height:34px}
 .sl-banner h2{font-size:1.2rem}.sl-analysis-head{align-items:flex-start;flex-direction:column}
 .sl-row{align-items:flex-start}.sl-row .main{flex-basis:100%}
 .stApp [data-testid="stHorizontalBlock"]{flex-wrap:wrap;gap:.6rem}
}

/* ---------- native widgets ---------- */
.stApp [data-testid="stWidgetLabel"] p{font-weight:600;font-size:.86rem;color:var(--sl-text)}
.stApp [data-testid="stTextInput"] input,.stApp [data-testid="stTextArea"] textarea{font-size:.93rem}
.stApp [data-testid="stFileUploaderDropzone"]{background:var(--sl-surface-2);border:1.5px dashed var(--sl-border-strong);border-radius:var(--sl-radius-sm);min-height:132px;display:flex;align-items:center;justify-content:center}
.stApp [data-testid="stFileUploaderDropzone"]:hover{border-color:var(--sl-primary)}
.stApp [class*="sl_invalid"] [data-testid="stFileUploaderDropzone"]{border-color:var(--sl-danger-fg);background:var(--sl-danger-bg)}
.stApp [class*="sl_invalid"] input,.stApp [class*="sl_invalid"] textarea{border-color:var(--sl-danger-fg)!important}
.stApp [class*="sl_invalid"] [data-baseweb="select"] > div,.stApp [class*="sl_invalid"] [data-baseweb="input"],.stApp [class*="sl_invalid"] [data-baseweb="textarea"]{border-color:var(--sl-danger-fg)!important}
.stApp button:focus-visible,.stApp input:focus-visible,.stApp textarea:focus-visible,.stApp [role="button"]:focus-visible,.stApp [role="radio"]:focus-visible,.stApp [role="option"]:focus-visible{outline:2px solid var(--sl-focus)!important;outline-offset:2px}
.stApp .stButton button,.stApp [data-testid="stBaseButton-primary"],.stApp [data-testid="stBaseButton-secondary"]{min-height:44px;border-radius:var(--sl-radius-sm);font-weight:600}
.stApp .stButton button[kind="tertiary"],.stApp [data-testid="stBaseButton-tertiary"]{min-height:32px;text-decoration:underline;text-underline-offset:3px;color:var(--sl-primary);font-weight:600}
.stApp [data-testid="stBaseButton-primary"]:hover:not(:disabled),.stApp [data-testid="stBaseButton-primary"]:focus:not(:disabled){background:var(--sl-primary-hover);border-color:var(--sl-primary-hover);color:var(--sl-primary-contrast)}
.stApp [data-testid="stBaseButton-primary"]{background:var(--sl-primary);border-color:var(--sl-primary);color:var(--sl-primary-contrast)}
.stApp .stButton button:disabled{opacity:.55}

@media (prefers-reduced-motion: reduce){.sl-thumb::after,.sl-pipeline li.is-active .dot i{animation:none}.sl-bar > i{transition:none}}
"""



def stylesheet() -> str:
    """Return the complete fixed-Light stylesheet for the application."""
    return (
        f":root{{{_vars(LIGHT)}color-scheme:light!important;}}"
        + icon_css()
        + _BASE_CSS
    )


def run_script(source: str) -> None:
    """Execute page JavaScript; retained for chrome.py focus management."""
    try:
        st.html(f"<script>{source}</script>", unsafe_allow_javascript=True)
    except TypeError:  # Compatibility with Streamlit versions without this argument.
        import streamlit.components.v1 as components

        components.html(f"<script>{source}</script>", height=0)


def inject() -> None:
    """Inject the fixed Light theme stylesheet; no theme switching is run."""
    st.html(f"<style>{stylesheet()}</style>")
