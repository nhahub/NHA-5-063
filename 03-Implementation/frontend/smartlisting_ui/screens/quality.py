"""Optional display and seller-triggered reassessment; original records never overwritten."""
import os
import streamlit as st
from ..seller_guide import seller_score, technical_view_enabled
from ..conversational_agent import answer_question, MAX_TURNS, MAX_QUESTION
from ..api import ApiError
from ..quality import quality_score, consensus, consensus_summary, report_bytes, reassess_correction, report_html


def summary(result):
    score = quality_score(result)
    display = seller_score(result)
    with st.container(border=True):
        st.subheader('Listing consistency')
        st.metric('Product type & color', display['label'])
        st.progress(score.resolved/2, text=f'{score.resolved} of 2 details checked with enough evidence')
        st.caption(display['detail'])
        if score.unresolved:
            st.write('A final score is not available until the remaining details can be checked.')
        st.caption('Only the product type and color are checked. This is not a guarantee of overall listing quality.')
        if score.confirmed==2 and result.review_state!='READY':
            st.info('The two checked details agree, but another review is still needed.')


def technical_summary(result):
    score = quality_score(result)
    st.write(f'Possible consistency score: {score.label}/100. Each attribute contributes 50 points.')
    candidates = consensus(result)
    if candidates:
        st.markdown('**Visual evidence (experimental paths)**')
        st.dataframe([{'Visual path':r['reader'], 'Color':r['color'].replace('_',' / ').title(), 'Score':f"{r['score']:.2%}" if r['score'] is not None else 'Not reported'} for r in candidates],hide_index=True)
        agreement=consensus_summary(result)
        if agreement and agreement['color']:
            st.write(f"{agreement['support']}/{agreement['total']} paths agree on {agreement['color']}. Title relation: {agreement['title_relation']}.")
        st.caption('Advisory only. TTA reuses CNN. Scores are not calibrated across models and do not change review routing.')
    st.caption('Guidance uses retrieved local policy cards; the optional language service cannot change the assessment or save decisions.')
    enabled=os.getenv('SMARTLISTING_GUIDE_LLM_ENABLED','0')=='1'
    history=st.session_state.get('_sl_chat_histories',{}).get(result.listing_id,[])
    last=history[-1]['answer'] if history else None
    if last:
        st.caption('Retrieved sources: '+'; '.join(dict.fromkeys(last['sources'])))
        st.write('Agent workflow trace')
        st.dataframe(last['trace'],hide_index=True)
        st.caption('Selected knowledge IDs: '+(', '.join(last['retrieved_ids']) or 'none'))
        st.caption('Language route: '+last['llm_status']+' · '+str(last['llm_model'] or 'local deterministic guidance'))
        if last.get('metrics_ms'):
            st.write('Local model timings (ms):',last['metrics_ms'])
    else:
        st.caption('Local LLM option: '+('enabled' if enabled else 'disabled')+'. No help answer requested yet.')


def help_panel(state,result):
    with st.expander('Need help? Ask Copilot'):
        st.caption('Ask about this product, the suggested correction, your score or the next step.')
        st.caption('Your conversation stays in this browser session. Questions may be processed by the local language model. Avoid entering sensitive information.')
        histories=st.session_state.setdefault('_sl_chat_histories',{})
        lid=result.listing_id
        history=histories.setdefault(lid,[])
        # Bounded session memory, isolated by listing. Do not retain all old products.
        for old in list(histories):
            if len(histories)<=10: break
            if old!=lid: histories.pop(old,None)
        key='w_chat_'+lid
        if st.button('Clear conversation',key=key+'_clear',disabled=not history):
            history.clear()
        st.caption('Try: Why does my title need a change? · What is my score? · How do I check a saved correction?')
        for turn in history:
            with st.chat_message('user'):
                st.text(turn['question'])
            with st.chat_message('assistant'):
                _show_answer(turn['answer'])
        with st.form(key=key+'_form',clear_on_submit=True):
            question=st.text_input('Ask Copilot',placeholder='What should I change in this listing?',max_chars=MAX_QUESTION,key=key+'_question')
            ask=st.form_submit_button('Send',type='primary')
        if ask:
            question=question.strip()
            if not question:
                st.info('Enter a question about this listing.')
            else:
                previous={'listing_id':lid,'question':history[-1]['question'],'intent':history[-1]['answer']['intent']} if history else None
                with st.spinner('Checking your product and relevant guidance…'):
                    answer=answer_question(result,question,previous=previous,effective=state.effective,
                                           decided_text=state.decided_text,comparison=state.reassessments.get(lid),
                                           llm=os.getenv('SMARTLISTING_GUIDE_LLM_ENABLED','0')=='1')
                history.append({'question':question,'answer':answer})
                del history[:-MAX_TURNS]
                st.rerun()
        st.caption('You remain in control. Nothing is published automatically.')


def _show_answer(answer):
    # No unvalidated model output is ever streamed/rendered. All text here is
    # assembled from current evidence and approved knowledge after validation.
    for sentence in answer['sentences']:
        st.write(sentence)
    if answer.get('suggested_title'):
        st.caption('Title to review')
        st.text(answer['suggested_title'])
    st.caption('Based on this product check and seller guidance.')


def actions(state, client, result):
    with st.expander('Check a saved correction or download your report'):
        for suggestion in result.suggestions:
            if suggestion.is_replacement and state.effective.get(suggestion.suggestion_id) in {'ACCEPTED','EDITED'}:
                if st.button('Reassess saved title',key='w_reassess_'+suggestion.suggestion_id):
                    try:
                        with st.spinner('Reassessing the same image with your saved title…'):
                            state.reassessments[result.listing_id]=reassess_correction(client,result,suggestion)
                            state.quality_exports.pop(result.listing_id, None)
                    except (ApiError, ValueError, KeyError) as exc:
                        st.error(str(exc) if technical_view_enabled() else 'Could not check the saved title. Please retry or reopen the listing.')
        comparison=state.reassessments.get(result.listing_id)
        if comparison:
            cols=st.columns(2)
            for col,side in zip(cols,('before','after')):
                with col:
                    score=comparison[side+'_score']
                    label=str(score['lower']) if score['lower']==score['upper'] else f"{score['lower']}–{score['upper']}"
                    st.metric(side.title()+' consistency / 100',label)
                    st.write(comparison[side+'_title'])
                    st.caption({'READY':'No difference detected','NEEDS_REVIEW':'Needs a check','HIGH_PRIORITY':'Review first'}.get(comparison[side+'_state'],'Review result'))
            if comparison['after_provider_failure']:
                st.warning('The new check could not finish. Improvement has not been confirmed.')
            st.dataframe([{'Detail':{'PRODUCT_TYPE':'Product type','COLOR':'Color'}.get(f['attribute'], 'Other'), 'Result':{'MATCH':'Agrees','MISMATCH':'Check difference','UNDETERMINED':'Please confirm','MISSING':'Not stated'}.get(f['status'],'Please confirm')} for f in comparison['after_findings']],hide_index=True)
            st.caption('Both checks are saved. Your original listing remains unchanged, and nothing was published.')
        if not comparison:
            st.caption('After saving a title correction, you can check it again. The report includes your saved decisions and results.')
        if st.button('Prepare / refresh quality report',key='w_prepare_quality_report'):
            state.quality_exports.pop(result.listing_id,None)
            try:
                history=client.decisions(result.listing_id)
                state.quality_exports[result.listing_id]=(report_html(result,history,comparison),report_bytes(result,history,comparison))
            except ApiError:
                st.warning('Decision history unavailable; report export disabled to avoid an incomplete audit record.')
        exported=state.quality_exports.get(result.listing_id)
        if exported:
            st.download_button('Export quality report (HTML)',exported[0],file_name=result.listing_id+'-quality.html',mime='text/html',key='w_export_quality_html')
            if technical_view_enabled():
                st.download_button('Download technical audit (JSON)',exported[1],file_name=result.listing_id+'-quality.json',mime='application/json',key='w_export_quality')
