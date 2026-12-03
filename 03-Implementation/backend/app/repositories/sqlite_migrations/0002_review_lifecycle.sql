-- Preserve original assessments and seller decisions; link each completed recheck.
CREATE TABLE review_reassessments (
    link_id INTEGER PRIMARY KEY AUTOINCREMENT,
    original_assessment_id INTEGER NOT NULL REFERENCES assessments(assessment_id),
    rechecked_assessment_id INTEGER NOT NULL UNIQUE REFERENCES assessments(assessment_id),
    decision_id TEXT NOT NULL REFERENCES seller_decisions(decision_id),
    original_listing_json TEXT NOT NULL,
    rechecked_listing_json TEXT NOT NULL,
    recorded_at TEXT NOT NULL,
    CHECK (original_assessment_id <> rechecked_assessment_id)
);
CREATE INDEX ix_review_reassessments_original ON review_reassessments(original_assessment_id, link_id);
