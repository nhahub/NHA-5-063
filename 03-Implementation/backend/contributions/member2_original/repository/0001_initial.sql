-- 0001_initial.sql  (SmartListing, contract 1.0.0-draft)
-- Owner: Member 2. Column names mirror the shared Pydantic schemas exactly.
--
-- Design notes
--  * Pydantic is the validation boundary. Provisional enum spellings and length bounds are
--    deliberately NOT duplicated as CHECK constraints, so a contract change does not force a
--    schema migration. Structural rules (keys, NOT NULL, FKs, UNIQUE, 0..1 confidence) are enforced here.
--  * Timestamps are TEXT, always UTC, fixed format YYYY-MM-DDTHH:MM:SS.ffffff+00:00
--    (fixed width, so lexicographic order equals chronological order).
--  * History is never deleted: assessments are versioned, decisions are append-only.

CREATE TABLE listings (
    listing_id                TEXT PRIMARY KEY CHECK (length(listing_id) > 0),
    product_id                TEXT NOT NULL CHECK (length(product_id) > 0),
    image_path_or_upload_ref  TEXT NOT NULL CHECK (length(image_path_or_upload_ref) > 0),
    seller_title              TEXT NOT NULL CHECK (length(seller_title) > 0),
    seller_description        TEXT,
    seller_category           TEXT,
    created_at                TEXT NOT NULL,
    updated_at                TEXT NOT NULL
);

CREATE INDEX ix_listings_product_id ON listings (product_id);

-- One row per assessment VERSION. Exactly one row per listing has is_current = 1.
CREATE TABLE assessments (
    assessment_id           INTEGER PRIMARY KEY AUTOINCREMENT,
    listing_id              TEXT NOT NULL REFERENCES listings (listing_id),
    version                 INTEGER NOT NULL CHECK (version >= 1),
    is_current              INTEGER NOT NULL DEFAULT 1 CHECK (is_current IN (0, 1)),
    overall_severity        TEXT NOT NULL,
    inconsistency_level     TEXT NOT NULL,
    review_state            TEXT NOT NULL,
    assessed_at             TEXT NOT NULL,
    mode                    TEXT NOT NULL,
    -- nested MismatchReport (listing_id is shared with the assessment)
    report_rule_version     TEXT NOT NULL,
    -- nested MismatchReport.provider_meta (all NULL when the report carries none)
    report_provider_name    TEXT,
    report_provider_mode    TEXT,
    report_provider_is_stub INTEGER CHECK (report_provider_is_stub IN (0, 1)),
    report_provider_note    TEXT,
    recorded_at             TEXT NOT NULL,
    UNIQUE (listing_id, version),
    CHECK (
        (report_provider_name IS NULL AND report_provider_mode IS NULL
            AND report_provider_is_stub IS NULL AND report_provider_note IS NULL)
        OR
        (report_provider_name IS NOT NULL AND report_provider_mode IS NOT NULL
            AND report_provider_is_stub IS NOT NULL)
    )
);

CREATE UNIQUE INDEX ux_assessments_current ON assessments (listing_id) WHERE is_current = 1;
CREATE INDEX ix_assessments_queue ON assessments (review_state, assessed_at, listing_id) WHERE is_current = 1;

-- MismatchReport.attributes (one finding per attribute, order preserved by position)
CREATE TABLE assessment_findings (
    assessment_id  INTEGER NOT NULL REFERENCES assessments (assessment_id),
    position       INTEGER NOT NULL CHECK (position >= 0),
    name           TEXT NOT NULL,
    status         TEXT NOT NULL,
    reason_code    TEXT NOT NULL,
    severity       TEXT NOT NULL,
    confidence     REAL CHECK (confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0)),
    image_value    TEXT,
    text_value     TEXT,
    PRIMARY KEY (assessment_id, position),
    UNIQUE (assessment_id, name)
);

-- ListingAssessment.evidence_flags (order preserved)
CREATE TABLE assessment_evidence_flags (
    assessment_id  INTEGER NOT NULL REFERENCES assessments (assessment_id),
    position       INTEGER NOT NULL CHECK (position >= 0),
    flag           TEXT NOT NULL,
    PRIMARY KEY (assessment_id, position)
);

-- SuggestedFix. suggestion_id is globally unique (decisions reference it).
CREATE TABLE suggested_fixes (
    fix_seq        INTEGER PRIMARY KEY AUTOINCREMENT,
    suggestion_id  TEXT NOT NULL UNIQUE CHECK (length(suggestion_id) > 0),
    listing_id     TEXT NOT NULL REFERENCES listings (listing_id),
    field          TEXT NOT NULL,
    original_text  TEXT NOT NULL CHECK (length(original_text) > 0),
    proposed_text  TEXT NOT NULL CHECK (length(proposed_text) > 0),
    reason_code    TEXT NOT NULL,
    template_id    TEXT NOT NULL,
    status         TEXT NOT NULL,
    created_at     TEXT NOT NULL,
    updated_at     TEXT NOT NULL,
    UNIQUE (suggestion_id, listing_id)
);

CREATE INDEX ix_suggested_fixes_listing ON suggested_fixes (listing_id, fix_seq);

-- Which fixes were produced with which assessment version (atomic with the assessment).
CREATE TABLE assessment_suggested_fixes (
    assessment_id  INTEGER NOT NULL REFERENCES assessments (assessment_id),
    suggestion_id  TEXT NOT NULL REFERENCES suggested_fixes (suggestion_id),
    position       INTEGER NOT NULL CHECK (position >= 0),
    PRIMARY KEY (assessment_id, suggestion_id),
    UNIQUE (assessment_id, position)
);

CREATE INDEX ix_assessment_fixes_suggestion ON assessment_suggested_fixes (suggestion_id);

-- SellerDecision. Append-only. (suggestion_id, listing_id) must be an existing fix OF THAT listing.
CREATE TABLE seller_decisions (
    decision_seq   INTEGER PRIMARY KEY AUTOINCREMENT,
    decision_id    TEXT NOT NULL UNIQUE CHECK (length(decision_id) > 0),
    listing_id     TEXT NOT NULL REFERENCES listings (listing_id),
    suggestion_id  TEXT NOT NULL,
    choice         TEXT NOT NULL,
    edited_text    TEXT,
    decided_at     TEXT NOT NULL,
    recorded_at    TEXT NOT NULL,
    FOREIGN KEY (suggestion_id, listing_id) REFERENCES suggested_fixes (suggestion_id, listing_id)
);

CREATE INDEX ix_seller_decisions_listing ON seller_decisions (listing_id, decided_at, decision_seq);
CREATE INDEX ix_seller_decisions_suggestion ON seller_decisions (suggestion_id, decided_at, decision_seq);

-- Immutability guards for history tables.
CREATE TRIGGER trg_seller_decisions_no_update BEFORE UPDATE ON seller_decisions
BEGIN
    SELECT RAISE(ABORT, 'seller_decisions is append-only');
END;

CREATE TRIGGER trg_seller_decisions_no_delete BEFORE DELETE ON seller_decisions
BEGIN
    SELECT RAISE(ABORT, 'seller_decisions is append-only');
END;

CREATE TRIGGER trg_assessments_no_delete BEFORE DELETE ON assessments
BEGIN
    SELECT RAISE(ABORT, 'assessments are never deleted');
END;

-- Only is_current may change on an assessment row (superseding it by a newer version).
CREATE TRIGGER trg_assessments_immutable BEFORE UPDATE OF
    assessment_id, listing_id, version, overall_severity, inconsistency_level, review_state,
    assessed_at, mode, report_rule_version, report_provider_name, report_provider_mode,
    report_provider_is_stub, report_provider_note, recorded_at
ON assessments
BEGIN
    SELECT RAISE(ABORT, 'assessment versions are immutable');
END;

CREATE TRIGGER trg_findings_no_update BEFORE UPDATE ON assessment_findings
BEGIN
    SELECT RAISE(ABORT, 'assessment_findings is append-only');
END;

CREATE TRIGGER trg_findings_no_delete BEFORE DELETE ON assessment_findings
BEGIN
    SELECT RAISE(ABORT, 'assessment_findings is append-only');
END;

CREATE TRIGGER trg_flags_no_update BEFORE UPDATE ON assessment_evidence_flags
BEGIN
    SELECT RAISE(ABORT, 'assessment_evidence_flags is append-only');
END;

CREATE TRIGGER trg_flags_no_delete BEFORE DELETE ON assessment_evidence_flags
BEGIN
    SELECT RAISE(ABORT, 'assessment_evidence_flags is append-only');
END;
