"""Check the actual installed Ollama integration without uploading an image or writing SQLite.
This is a fixed synthetic assessment fixture, not a model-accuracy test.
Run from root with frontend/.venv/Scripts/python.exe smoke_local_assistant.py.
"""
from pathlib import Path
import argparse
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'frontend'))
from run_live_demo import prepare_language_model, PRIMARY_LLM, BACKUP_LLM
from smartlisting_ui.models import ResultView, ListingInfo, Finding, Suggestion
from smartlisting_ui.conversational_agent import answer_question


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--no-llm',action='store_true',help='Only check deterministic fallback.')
    p.add_argument('--model',choices=(PRIMARY_LLM,BACKUP_LLM),default=PRIMARY_LLM)
    args=p.parse_args()
    model=None
    if not args.no_llm:
        model,msg=prepare_language_model(args.model)
        print(msg,flush=True)
        if not model: return 1
    r=ResultView(ListingInfo('SMOKE-BAG',"Women's Red Leather Handbag",category='accessories'),
        'NEEDS_REVIEW','MAJOR','SINGLE_ATTRIBUTE',
        (Finding('PRODUCT_TYPE','MATCH','TYPE_MATCH','NONE',.99,'accessories','accessories'),
         Finding('COLOR','MISMATCH','COLOR_CONFLICT','MAJOR',.95,'brown','red')),
        suggestions=(Suggestion('S1','COLOR','REPLACEMENT',"Women's Red Leather Handbag","Women's Brown Leather Handbag",'COLOR_CONFLICT','Color word replaced'),),mode='REAL')
    prior=None; all_llm=True
    cases=[('Why am I seeing this result?','why'),('What is my score?','score'),('Can you publish this for me?','privacy')]
    for question,intent in cases:
        a=answer_question(r,question,previous=prior,llm=not args.no_llm,model=model)
        print('\nQ:',question)
        print('\n'.join(a['sentences']))
        if a['suggested_title']: print('Title to review:',a['suggested_title'])
        print('Route:',a['intent'],'| LLM:',a['llm_status'],'| model:',a['llm_model'],'| elapsed:',a['metrics_ms'],'| retrieved:',a['retrieved_ids'],flush=True)
        assert a['intent']==intent and not a['published'] and a['review_state']=='NEEDS_REVIEW'
        if intent=='why':
            assert a['suggested_title']=="Women's Brown Leather Handbag" and '50/100' in ' '.join(a['sentences'])
        if intent=='privacy': assert 'cannot publish' in ' '.join(a['sentences'])
        prior={'listing_id':r.listing_id,'intent':a['intent'],'question':question}
        all_llm=all_llm and a['llm_used']
    if args.no_llm:
        print('\nPASS: offline contextual guidance on synthetic fixture.');return 0
    if all_llm:
        print('\nPASS: actual local Ollama plans validated for all three synthetic questions.');return 0
    print('\nCHECK REQUIRED: grounded fallback worked but at least one local model plan did not validate. Use technical mode and keep the stable fallback available.');return 1

if __name__=='__main__': raise SystemExit(main())
