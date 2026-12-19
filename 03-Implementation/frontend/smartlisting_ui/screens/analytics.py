"""Live aggregate data from the configured repository; no mock metrics."""

from ..i18n import t, localize_html
import streamlit as st
from ..api import ApiError


def render(state, client):
    st.header(t('Seller quality analytics'))
    st.caption(t('Current saved assessments in this service and processing mode. Reassessments are separate listing records. Decisions are recorded actions, not verified corrections.'))
    try:
        data = client.quality_analytics()
    except ApiError as exc:
        st.warning(t('Analytics requires SQLite storage.' if exc.status == 501 else exc.seller_message(client.base_url)))
        return
    states = data['review_states']
    findings = data['attribute_statuses']
    decisions = data['recorded_decisions']
    total = data['listings_assessed']
    st.caption(t('Saved results' if data['durable'] else 'Temporary results'))
    if data['mode'] != 'REAL':
        st.warning(t('Demonstration results, not live product checks.'))
    cols = st.columns(4)
    cols[0].metric(t('Assessed listings'), total)
    cols[1].metric(t('Ready'), states.get('READY', 0))
    cols[2].metric(t('Review required'), states.get('NEEDS_REVIEW',0)+states.get('HIGH_PRIORITY',0))
    cols[3].metric(t('Mismatch findings'), findings.get('MISMATCH',0))
    if total:
        matched = findings.get('MATCH',0)
        conflicts = findings.get('MISMATCH',0)
        st.caption(t(f'Aggregate type & color consistency: {100*matched/(2*total):.1f}–{100*(2*total-conflicts)/(2*total):.1f}/100 (equal weight per attribute; unresolved evidence forms the range).'))
    if not total:
        st.info(t('No assessments saved in this mode yet.'))
    for heading, values in [('Review states',states), ('Attribute outcomes',findings),('Seller-stated categories',data['seller_categories']),('Recorded decisions (all history for current listings)',decisions)]:
        st.subheader(t(heading))
        if values:
            labels={'READY':'No difference detected','NEEDS_REVIEW':'Needs a check','HIGH_PRIORITY':'Review first','MATCH':'Agrees','MISMATCH':'Difference found','UNDETERMINED':'Needs confirmation','MISSING':'Missing detail','ACCEPT':'Accepted','EDIT':'Edited','IGNORE':'Ignored','ACCEPTED':'Accepted','EDITED':'Edited','IGNORED':'Ignored'}
            rows = [{t('Label'):t(labels.get(k,k.replace('_',' ').capitalize())),t('Count'):v} for k,v in sorted(values.items())]
            st.bar_chart(rows,x=t('Label'),y=t('Count'),horizontal=True)
            st.dataframe(rows,hide_index=True)
        else:
            st.caption(t('No records.'))
    st.button(t('Refresh analytics'), key='w_refresh_analytics')
