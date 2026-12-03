"""Live aggregate data from the configured repository; no mock metrics."""
import streamlit as st
from ..api import ApiError


def render(state, client):
    st.header('Seller quality analytics')
    st.caption('Current saved assessments in this service and processing mode. Reassessments are separate listing records. Decisions are recorded actions, not verified corrections.')
    try:
        data = client.quality_analytics()
    except ApiError as exc:
        st.warning('Analytics requires SQLite storage.' if exc.status == 501 else exc.seller_message(client.base_url))
        return
    states = data['review_states']
    findings = data['attribute_statuses']
    decisions = data['recorded_decisions']
    total = data['listings_assessed']
    st.caption('Saved results' if data['durable'] else 'Temporary results')
    if data['mode'] != 'REAL':
        st.warning('Demonstration results, not live product checks.')
    cols = st.columns(4)
    cols[0].metric('Assessed listings', total)
    cols[1].metric('Ready', states.get('READY', 0))
    cols[2].metric('Review required', states.get('NEEDS_REVIEW',0)+states.get('HIGH_PRIORITY',0))
    cols[3].metric('Mismatch findings', findings.get('MISMATCH',0))
    if total:
        matched = findings.get('MATCH',0)
        conflicts = findings.get('MISMATCH',0)
        st.caption(f'Aggregate type & color consistency: {100*matched/(2*total):.1f}–{100*(2*total-conflicts)/(2*total):.1f}/100 (equal weight per attribute; unresolved evidence forms the range).')
    if not total:
        st.info('No assessments saved in this mode yet.')
    for heading, values in [('Review states',states), ('Attribute outcomes',findings),('Seller-stated categories',data['seller_categories']),('Recorded decisions (all history for current listings)',decisions)]:
        st.subheader(heading)
        if values:
            labels={'READY':'No difference detected','NEEDS_REVIEW':'Needs a check','HIGH_PRIORITY':'Review first','MATCH':'Agrees','MISMATCH':'Difference found','UNDETERMINED':'Needs confirmation','MISSING':'Missing detail','ACCEPT':'Accepted','EDIT':'Edited','IGNORE':'Ignored','ACCEPTED':'Accepted','EDITED':'Edited','IGNORED':'Ignored'}
            rows = [{'Label':labels.get(k,k.replace('_',' ').capitalize()),'Count':v} for k,v in sorted(values.items())]
            st.bar_chart(rows,x='Label',y='Count',horizontal=True)
            st.dataframe(rows,hide_index=True)
        else:
            st.caption('No records.')
    st.button('Refresh analytics', key='w_refresh_analytics')
