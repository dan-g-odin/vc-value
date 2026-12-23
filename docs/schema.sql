-- PostgreSQL-portable DDL for Five-Export Investment-Performance Database (Build 2026-12-21)
-- Generated deterministically from DuckDB schemas: raw, core, views, ops

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS core;
CREATE SCHEMA IF NOT EXISTS views;
CREATE SCHEMA IF NOT EXISTS ops;

-- ==================== SCHEMA: core ====================

CREATE TABLE core."companies" (
    "company_id" TEXT NOT NULL,
    "name" TEXT,
    "sector_group" TEXT,
    "sector_detail" TEXT,
    "hq_country" TEXT,
    "hq_state" TEXT,
    "hq_city" TEXT,
    "founded_year" INTEGER,
    "founded_basis" TEXT,
    "status" TEXT,
    "primary_exit_ref" TEXT,
    "primary_exit_type" TEXT,
    "primary_exit_date" TEXT,
    "n_listings" INTEGER,
    "n_deals" INTEGER,
    "in_ipo" BOOLEAN,
    "in_post" BOOLEAN,
    "in_ma" BOOLEAN,
    "in_fr" BOOLEAN,
    "in_vc" BOOLEAN,
    "fr_depth" TEXT,
    "private_capital_usd_m" DOUBLE PRECISION,
    "private_capital_src" TEXT,
    "private_capital_fr_usd_m" DOUBLE PRECISION,
    "private_capital_ipo_usd_m" DOUBLE PRECISION,
    "private_capital_ma_usd_m" DOUBLE PRECISION,
    "private_capital_conflict_gt20pct" BOOLEAN,
    "src_export" TEXT,
    "src_version" TEXT,
    "src_table" TEXT,
    "src_key" TEXT,
    PRIMARY KEY ("company_id")
);

CREATE TABLE core."deals" (
    "deal_id" TEXT NOT NULL,
    "company_id" TEXT,
    "name" TEXT,
    "acquirer" TEXT,
    "acquirer_key" TEXT,
    "acquirer_type" TEXT,
    "acquirer_ticker" TEXT,
    "acquirer_parent" TEXT,
    "announced_date" TEXT,
    "closed_date" TEXT,
    "closed_basis" TEXT,
    "status" TEXT,
    "status_label" TEXT,
    "value_usd_m" DOUBLE PRECISION,
    "value_basis" TEXT,
    "value_type" TEXT,
    "value_scope" TEXT,
    "value_scope_label" TEXT,
    "value_local_m" DOUBLE PRECISION,
    "value_ccy" TEXT,
    "stake_pct" DOUBLE PRECISION,
    "upfront_usd_m" DOUBLE PRECISION,
    "contingent_max_usd_m" DOUBLE PRECISION,
    "cash_pct" DOUBLE PRECISION,
    "consideration" TEXT,
    "terms" TEXT,
    "backing" TEXT,
    "sector_group" TEXT,
    "sector_detail" TEXT,
    "hq_country" TEXT,
    "hq_state" TEXT,
    "hq_city" TEXT,
    "founded_year" INTEGER,
    "capital_raised_usd_m" DOUBLE PRECISION,
    "us_investor" TEXT,
    "booked_consideration_usd_m" DOUBLE PRECISION,
    "booked_goodwill_usd_m" DOUBLE PRECISION,
    "booked_period" TEXT,
    "booked_ref" TEXT,
    "conf" TEXT,
    "src_grade" TEXT,
    "gap" TEXT,
    "note" TEXT,
    "src_export" TEXT,
    "src_version" TEXT,
    "src_table" TEXT,
    "src_key" TEXT,
    PRIMARY KEY ("deal_id"),
    FOREIGN KEY ("company_id") REFERENCES core.companies ("company_id")
);

CREATE TABLE core."firms" (
    "firm_id" TEXT NOT NULL,
    "name" TEXT,
    "holder_type" TEXT,
    "core_venture" TEXT,
    "parent_firm_id" TEXT,
    "type_detail" TEXT,
    "note" TEXT,
    "src_export" TEXT,
    "src_version" TEXT,
    "src_table" TEXT,
    "src_key" TEXT,
    PRIMARY KEY ("firm_id")
);

CREATE TABLE core."funds" (
    "fund_id" TEXT NOT NULL,
    "firm_id" TEXT,
    "fund_name" TEXT,
    "vintage" INTEGER,
    "committed_usd_m" DOUBLE PRECISION,
    "committed_src" TEXT,
    "size_group" TEXT,
    "strategy" TEXT,
    "strategy_src" TEXT,
    "source" TEXT,
    "src_export" TEXT,
    "src_version" TEXT,
    "src_table" TEXT,
    "src_key" TEXT,
    PRIMARY KEY ("fund_id"),
    FOREIGN KEY ("firm_id") REFERENCES core.firms ("firm_id")
);

CREATE TABLE core."listings" (
    "listing_id" TEXT NOT NULL,
    "company_id" TEXT,
    "name" TEXT,
    "ticker" TEXT,
    "exchange" TEXT,
    "listing_date" TEXT,
    "date_basis" TEXT,
    "date_basis_label" TEXT,
    "priced_date" TEXT,
    "route" TEXT,
    "route_label" TEXT,
    "backing" TEXT,
    "backing_label" TEXT,
    "vc_basis" TEXT,
    "depth" TEXT,
    "cik" TEXT,
    "us_investor" TEXT,
    "offer_price_usd" DOUBLE PRECISION,
    "price_basis" TEXT,
    "shares_offered_m" DOUBLE PRECISION,
    "option_shares_m" DOUBLE PRECISION,
    "shares_out_m" DOUBLE PRECISION,
    "shares_out_unit" TEXT,
    "secondary_shares_m" DOUBLE PRECISION,
    "gross_proceeds_usd_m" DOUBLE PRECISION,
    "equity_value_usd_m" DOUBLE PRECISION,
    "lockup_days" INTEGER,
    "lockup_release" TEXT,
    "underwriters" TEXT,
    "dual_class" TEXT,
    "ads_ratio" DOUBLE PRECISION,
    "prospectus_ref" TEXT,
    "prospectus_form" TEXT,
    "founded_year" INTEGER,
    "age_at_listing" DOUBLE PRECISION,
    "sector_group" TEXT,
    "sector_detail" TEXT,
    "hq_country" TEXT,
    "hq_state" TEXT,
    "hq_city" TEXT,
    "capital_raised_usd_m" DOUBLE PRECISION,
    "ttm_revenue_usd_m" DOUBLE PRECISION,
    "sic" TEXT,
    "cusip" TEXT,
    "spac_name" TEXT,
    "spac_close_date" TEXT,
    "spac_pipe_usd_m" DOUBLE PRECISION,
    "spac_pipe_shares_m" DOUBLE PRECISION,
    "spac_redeemed_shares_m" DOUBLE PRECISION,
    "spac_ticker" TEXT,
    "spac_cik" TEXT,
    "outcome" TEXT,
    "outcome_label" TEXT,
    "end_date" TEXT,
    "counterparty" TEXT,
    "consideration" TEXT,
    "cash_per_unit_usd" DOUBLE PRECISION,
    "stock_ratio" DOUBLE PRECISION,
    "counterparty_close_usd" DOUBLE PRECISION,
    "other_per_unit_usd" DOUBLE PRECISION,
    "counterparty_ticker" TEXT,
    "src_grade" TEXT,
    "gap" TEXT,
    "note" TEXT,
    "src_export" TEXT,
    "src_version" TEXT,
    "src_table" TEXT,
    "src_key" TEXT,
    PRIMARY KEY ("listing_id"),
    FOREIGN KEY ("company_id") REFERENCES core.companies ("company_id")
);

CREATE TABLE core."positions" (
    "rel_id" TEXT NOT NULL,
    "firm_id" TEXT,
    "fund_id" TEXT,
    "exit_ref" TEXT,
    "company_id" TEXT,
    "entry_round" TEXT,
    "entry_date" TEXT,
    "entry_price_usd" DOUBLE PRECISION,
    "entry_price_basis" TEXT,
    "entry_amount_usd_m" DOUBLE PRECISION,
    "entry_basis" TEXT,
    "stake_pct" DOUBLE PRECISION,
    "stake_basis" TEXT,
    "stake_basis_label" TEXT,
    "stake_before_pct" DOUBLE PRECISION,
    "stake_after_pct" DOUBLE PRECISION,
    "shares" DOUBLE PRECISION,
    "shares_basis" TEXT,
    "proceeds_usd_m" DOUBLE PRECISION,
    "proceeds_basis" TEXT,
    "acquirer_shares" DOUBLE PRECISION,
    "value_basis" TEXT,
    "computed_hold_exit_usd_m" DOUBLE PRECISION,
    "computed_hold_y2_usd_m" DOUBLE PRECISION,
    "computed_hold_end_usd_m" DOUBLE PRECISION,
    "computed_return_on_entry_x" DOUBLE PRECISION,
    "computed_return_basis" TEXT,
    "conf" TEXT,
    "src_grade" TEXT,
    "holder_as_filed" TEXT,
    "evidence_ref" TEXT,
    "vc_set" TEXT,
    "vc_set_label" TEXT,
    "fund_basis" TEXT,
    "fund_conf" TEXT,
    "vehicle" TEXT,
    "primary_share" TEXT,
    "ira" TEXT,
    "board_seat" TEXT,
    "est" TEXT,
    "pilot_id" TEXT,
    "gap" TEXT,
    "note" TEXT,
    "src_export" TEXT,
    "src_version" TEXT,
    "src_table" TEXT,
    "src_key" TEXT,
    PRIMARY KEY ("rel_id")
);

CREATE TABLE core."post_ipo" (
    "listing_id" TEXT NOT NULL,
    "horizon_code" TEXT NOT NULL,
    "horizon_label" TEXT,
    "horizon_date" TEXT,
    "px_date" TEXT,
    "quoted_price_usd" DOUBLE PRECISION,
    "split_factor_f" DOUBLE PRECISION,
    "price_basis" TEXT,
    "price_basis_label" TEXT,
    "offer_used_usd" DOUBLE PRECISION,
    "stock_multiple_s" DOUBLE PRECISION,
    "qqq_multiple_q" DOUBLE PRECISION,
    "computed_s_from_px_f" DOUBLE PRECISION,
    "computed_value_vs_qqq" DOUBLE PRECISION,
    "computed_alpha_pts" DOUBLE PRECISION,
    "computed_years_listed" DOUBLE PRECISION,
    "computed_annualised_vs_qqq" DOUBLE PRECISION,
    "computed_market_value_usd_m" DOUBLE PRECISION,
    "src_export" TEXT,
    "src_version" TEXT,
    "src_table" TEXT,
    "src_key" TEXT,
    PRIMARY KEY ("listing_id", "horizon_code")
);

CREATE TABLE core."round_investors" (
    "round_investor_id" TEXT NOT NULL,
    "round_id" TEXT NOT NULL,
    "company_id" TEXT NOT NULL,
    "round_key" TEXT NOT NULL,
    "firm_id" TEXT,
    "fund_id" TEXT,
    "investor_as_stated" TEXT,
    "role" TEXT,
    "is_lead" BOOLEAN,
    "amount_usd_m" DOUBLE PRECISION,
    "shares" DOUBLE PRECISION,
    "basis" TEXT,
    "est" TEXT,
    "entry_date" TEXT,
    "source" TEXT,
    "gap" TEXT,
    "note" TEXT,
    "src_export" TEXT,
    "src_version" TEXT,
    "src_table" TEXT,
    "src_key" TEXT,
    PRIMARY KEY ("round_investor_id"),
    FOREIGN KEY ("round_id") REFERENCES core.rounds ("round_id"),
    FOREIGN KEY ("company_id") REFERENCES core.companies ("company_id")
);

CREATE TABLE core."rounds" (
    "round_id" TEXT NOT NULL,
    "company_id" TEXT NOT NULL,
    "round_key" TEXT NOT NULL,
    "close_date" TEXT,
    "date_basis" TEXT,
    "series" TEXT,
    "round_type" TEXT,
    "round_type_label" TEXT,
    "amount_usd_m" DOUBLE PRECISION,
    "amount_basis" TEXT,
    "computed_pre_money_usd_m" DOUBLE PRECISION,
    "post_money_usd_m" DOUBLE PRECISION,
    "post_money_basis" TEXT,
    "implied_post_money_usd_m" DOUBLE PRECISION,
    "price_per_share_usd" DOUBLE PRECISION,
    "price_basis" TEXT,
    "price_as_issued_usd" DOUBLE PRECISION,
    "price_ipo_basis_usd" DOUBLE PRECISION,
    "shares_issued" DOUBLE PRECISION,
    "source" TEXT,
    "src_grade" TEXT,
    "conf" TEXT,
    "last_private" BOOLEAN,
    "gap" TEXT,
    "note" TEXT,
    "src_export" TEXT,
    "src_version" TEXT,
    "src_table" TEXT,
    "src_key" TEXT,
    PRIMARY KEY ("round_id"),
    FOREIGN KEY ("company_id") REFERENCES core.companies ("company_id")
);

-- ==================== SCHEMA: ops ====================

CREATE TABLE ops."build_log" (
    "build_date" TEXT,
    "stage" TEXT,
    "item" TEXT,
    "status" TEXT,
    "metric" TEXT,
    "detail" TEXT
);

CREATE TABLE ops."conflicts" (
    "conflict_type" TEXT,
    "entity_table" TEXT,
    "entity_key" TEXT,
    "field_name" TEXT,
    "source_a" TEXT,
    "value_a" TEXT,
    "source_b" TEXT,
    "value_b" TEXT,
    "owner_used" TEXT,
    "detail" TEXT
);

CREATE TABLE ops."gaps" (
    "priority_tier" INTEGER,
    "gap_category" TEXT,
    "entity_table" TEXT,
    "entity_key" TEXT,
    "company_id" TEXT,
    "company_name" TEXT,
    "sector_group" TEXT,
    "exit_value_usd_m" DOUBLE PRECISION,
    "detail" TEXT
);

CREATE TABLE ops."orphans" (
    "child_table" TEXT,
    "child_key" TEXT,
    "parent_table" TEXT,
    "missing_parent_key" TEXT,
    "reason" TEXT
);

CREATE TABLE ops."overrides" (
    "table_name" TEXT,
    "key_value" TEXT,
    "column_name" TEXT,
    "old_value" TEXT,
    "new_value" TEXT,
    "reason" TEXT,
    "evidence_url" TEXT,
    "entered_by" TEXT,
    "date" TEXT,
    "status" TEXT
);

CREATE TABLE ops."raw_load_manifest" (
    "prefix" TEXT,
    "zip_file" TEXT,
    "export_name" TEXT,
    "export_version" TEXT,
    "version_role" TEXT,
    "build_date" TEXT,
    "as_of" TEXT,
    "table_name" TEXT,
    "versioned_table_name" TEXT,
    "csv_file" TEXT,
    "status" TEXT,
    "manifest_rows" INTEGER,
    "actual_rows" INTEGER,
    "column_count" INTEGER
);

CREATE TABLE ops."release_log" (
    "release_date" TEXT,
    "change_type" TEXT,
    "summary" TEXT
);

CREATE TABLE ops."supplements_benchmarks" (
    "benchmark_code" TEXT NOT NULL,
    "date" TEXT NOT NULL,
    "value" DOUBLE PRECISION NOT NULL,
    "source" TEXT NOT NULL,
    "access_date" TEXT NOT NULL,
    "method" TEXT NOT NULL,
    "confidence" TEXT,
    PRIMARY KEY ("benchmark_code", "date")
);

CREATE TABLE ops."supplements_firms" (
    "firm_id" TEXT NOT NULL,
    "name" TEXT NOT NULL,
    "holder_type" TEXT,
    "core_venture" TEXT,
    "parent_firm_id" TEXT,
    "type_detail" TEXT,
    "note" TEXT,
    "source" TEXT NOT NULL,
    "access_date" TEXT NOT NULL,
    "confidence" TEXT
);

CREATE TABLE ops."supplements_funds" (
    "fund_id" TEXT NOT NULL,
    "field" TEXT NOT NULL,
    "value" TEXT NOT NULL,
    "source" TEXT NOT NULL,
    "access_date" TEXT NOT NULL,
    "method" TEXT NOT NULL,
    "confidence" TEXT,
    PRIMARY KEY ("fund_id", "field")
);

CREATE TABLE ops."supplements_positions" (
    "rel_id" TEXT NOT NULL,
    "firm_id" TEXT NOT NULL,
    "fund_id" TEXT,
    "exit_ref" TEXT NOT NULL,
    "company_id" TEXT NOT NULL,
    "stake_before_pct" DOUBLE PRECISION,
    "stake_after_pct" DOUBLE PRECISION,
    "stake_basis" TEXT,
    "shares" DOUBLE PRECISION,
    "shares_basis" TEXT,
    "proceeds_usd_m" DOUBLE PRECISION,
    "holder_as_stated" TEXT,
    "vehicle" TEXT,
    "accession_number" TEXT NOT NULL,
    "evidence_url" TEXT NOT NULL,
    "exact_passage" TEXT NOT NULL,
    "access_date" TEXT NOT NULL,
    "confidence" TEXT
);

CREATE TABLE ops."version_diffs" (
    "prefix" TEXT,
    "old_version" TEXT,
    "new_version" TEXT,
    "table_name" TEXT,
    "old_rows" INTEGER,
    "new_rows" INTEGER,
    "rows_added" INTEGER,
    "rows_removed" INTEGER,
    "rows_changed" INTEGER,
    "material_overwrites" INTEGER,
    "unexplained_changes" INTEGER,
    "added_columns" TEXT,
    "removed_columns" TEXT
);

CREATE TABLE ops."version_material_changes" (
    "prefix" TEXT,
    "old_version" TEXT,
    "new_version" TEXT,
    "table_name" TEXT,
    "change_kind" TEXT,
    "row_key" TEXT,
    "field_name" TEXT,
    "old_value" TEXT,
    "new_value" TEXT,
    "stated_reason" TEXT,
    "explained" BOOLEAN
);

-- ==================== INDEXES ====================

CREATE INDEX idx_listings_company ON core.listings ("company_id");
CREATE INDEX idx_post_ipo_listing ON core.post_ipo ("listing_id");
CREATE INDEX idx_deals_company ON core.deals ("company_id");
CREATE INDEX idx_rounds_company ON core.rounds ("company_id");
CREATE INDEX idx_round_inv_round ON core.round_investors ("round_id");
CREATE INDEX idx_round_inv_firm ON core.round_investors ("firm_id");
CREATE INDEX idx_funds_firm ON core.funds ("firm_id");
CREATE INDEX idx_positions_firm ON core.positions ("firm_id");
CREATE INDEX idx_positions_fund ON core.positions ("fund_id");
CREATE INDEX idx_positions_exit ON core.positions ("exit_ref");
CREATE INDEX idx_positions_company ON core.positions ("company_id");

-- ==================== VIEWS (PostgreSQL-portable) ====================
-- Views defined in pipeline/07_views.py: views.company_panel, views.position_panel, views.benchmark_series

