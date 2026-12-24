from policyengine_us.model_api import *


class medicaid_cost_if_enrolled(Variable):
    value_type = float
    entity = Person
    label = "Medicaid cost if enrolled"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Annual full-benefit Medicaid cost if enrolled, anchored to state-by-"
        "cost-group MACPAC FY 2023 and FY 2024 full-year equivalent (FYE) "
        "per-enrollee spending (Exhibit 22), MACStats Exhibit 20 "
        "institutional and HCBS "
        "LTSS benchmarks, MedPAC-MACPAC non-institutional and non-LTSS "
        "Medicare dual wraparound benchmarks (Exhibits 16, 17, 18, and 29; "
        "MACStats Exhibit 19), and unwinding-bridged CMS NHE medical-cost "
        "growth. Primary-payer group anchors follow the strictly "
        "policy-invariant trait group (medicaid_cost_group), so Medicaid, SSI, "
        "and tax reforms never change expected medical cost via pathway "
        "reclassification (#8497). For non-LTSS enrollees enrolled in Medicare "
        "(medicare_enrolled), applies statutory secondary-payer non-LTSS acute "
        "wraparound pricing (42 U.S.C. 1396a(a)(25)), so Medicare eligibility "
        "reforms properly switch affected enrollees between primary-payer "
        "Medicaid and secondary Medicare wraparound while avoiding inflating "
        "default community duals with clinical-LOC HCBS/institutional LTSS "
        "outlays (unmodeled CPS dual LTSS is tracked separately in macro "
        "reconciliation, while identified LTSS/HCBS_LTSS recipients receive "
        "Exhibit 20 benchmarks). For non-LTSS, non-Medicare enrollees who "
        "concurrently hold employer-sponsored insurance (has_esi), applies "
        "the third-party liability (TPL) secondary-payer multiplier "
        "(calibration.gov.hhs.medicaid.secondary_payer.esi_cost_multiplier, "
        "calibrated modeling assumption default 0.22; 42 U.S.C. 1396a(a)(25), "
        "42 CFR 433.139(b)(1) and (b)(3), 42 U.S.C. 1396e), excluding "
        "identified LTSS/HCBS_LTSS recipients (where private ESI generally "
        "does not cover custodial long-term care) and Medicare duals "
        "(already valued at secondary-payer wraparound). Unflagged community "
        "AGED and DISABLED non-Medicare anchors retain embedded community "
        "HCBS outlays when LTSS receipt/setting inputs are absent, so the "
        "multiplier scales the full mixed community anchor for those "
        "unflagged enrollees while identified HCBS_LTSS/LTSS recipients stay "
        "at 1.0x. Multiplies by "
        "medicaid_slcsp_relative_cost_index (1.0 for the DISABLED cell, "
        "whatever the index holds; 1.0 in household mode for "
        "trait-fixed household isolation #10835; within-cell normalized and "
        "baseline-frozen in dataset mode for #8669 weight-linearity, with "
        "has_esi applied outside the cell partition so stored-input linearity "
        "and cell sample sizes are preserved)."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396a/#a-25",
        "https://www.ecfr.gov/current/title-42/section-433.139#p-433.139(b)(1)",
        "https://uscode.house.gov/us/usc/t42/s1396e/",
        # FY 2023, PDF pages 64-65, 69-71
        "https://www.macpac.gov/wp-content/uploads/2026/02/MACSTATS_Feb2026_WEB_508.pdf#page=64",
        # FY 2024, PDF pages 64-65, 69-71
        "https://www.macpac.gov/wp-content/uploads/2026/12/MACSTATS_Dec2026_WEB-508.pdf#page=64",
        # PDF pages 38-39, 43, 64
        "https://www.macpac.gov/wp-content/uploads/2026/10/Dec25_MedPAC_MACPAC_DualsDataBook-WEB508-FINAL.pdf#page=38",
    )

    def formula(person, period, parameters):
        state_code = person.household("state_code", period)
        cost_group = person("medicaid_cost_group", period)
        groups = cost_group.possible_values
        p = parameters(period).calibration.gov.hhs.medicaid.per_enrollee

        state_total = p.total[state_code]
        national_total = p.national.total
        state_ratio = np.divide(
            state_total,
            national_total,
            out=np.ones_like(state_total, dtype=float),
            where=national_total > 0,
        )

        def state_or_scaled_national(state_param, national_value):
            state_val = state_param[state_code]
            return where(state_val > 0, state_val, national_value * state_ratio)

        child_cost = state_or_scaled_national(p.child, p.national.child)
        parent_or_pregnant_cost = state_or_scaled_national(
            p.other_adult, p.national.other_adult
        )
        other_adult_cost = state_or_scaled_national(p.new_adult, p.national.new_adult)
        disabled_cost = (
            state_or_scaled_national(p.disabled, p.national.disabled)
            * p.disabled_non_institutional_factor
        )
        aged_non_medicare_cost = (
            state_or_scaled_national(p.aged, p.national.aged)
            * p.aged_non_institutional_factor
        )
        medicare_dual_cost = (
            p.medicare_dual_non_ltss.medicare_premiums
            + p.medicare_dual_non_ltss.acute_wraparound * state_ratio
        )
        ltss_cost = p.institutional_ltss * state_ratio
        hcbs_ltss_cost = p.hcbs_ltss * state_ratio

        primary_per_enrollee = select(
            [
                cost_group == groups.LTSS,
                cost_group == groups.HCBS_LTSS,
                cost_group == groups.AGED,
                cost_group == groups.DISABLED,
                cost_group == groups.CHILD,
                cost_group == groups.ADULT_PARENT_OR_PREGNANT,
                cost_group == groups.ADULT_OTHER,
            ],
            [
                ltss_cost,
                hcbs_ltss_cost,
                aged_non_medicare_cost,
                disabled_cost,
                child_cost,
                parent_or_pregnant_cost,
                other_adult_cost,
            ],
            default=other_adult_cost,
        )

        medicare_enrolled = person("medicare_enrolled", period)
        is_any_ltss = (cost_group == groups.LTSS) | (cost_group == groups.HCBS_LTSS)
        is_dual_non_ltss = ~is_any_ltss & medicare_enrolled
        base_per_enrollee = where(
            is_dual_non_ltss, medicare_dual_cost, primary_per_enrollee
        )

        # Third-party liability (42 U.S.C. 1396a(a)(25), 42 CFR 433.139(b)(1)
        # and (b)(3), 42 U.S.C. 1396e): when an enrollee holds employer-sponsored
        # insurance (has_esi), ESI pays primary for acute care and Medicaid pays
        # secondary wraparound. Exclude identified LTSS/HCBS_LTSS recipients
        # (private ESI generally excludes custodial LTSS, leaving Medicaid
        # primary) and Medicare duals (already priced at secondary-payer acute
        # wraparound above). For unflagged community AGED/DISABLED non-Medicare
        # enrollees (whose mixed anchors retain embedded community HCBS when
        # LTSS receipt/setting inputs are absent), the multiplier scales the
        # full mixed community anchor.
        esi_secondary_applies = (
            person("has_esi", period) & ~is_any_ltss & ~medicare_enrolled
        )
        esi_cost_multiplier = parameters(
            period
        ).calibration.gov.hhs.medicaid.secondary_payer.esi_cost_multiplier
        payer_multiplier = where(esi_secondary_applies, esi_cost_multiplier, 1.0)

        # Price the DISABLED cell at its anchor whatever the index holds: a
        # stored or supplied index can predate the flat cell, and a reform that
        # moves someone in from the Medicare dual cell keeps their baseline index.
        in_disabled_cell = (cost_group == groups.DISABLED) & ~medicare_enrolled
        relative_index = where(
            in_disabled_cell,
            1.0,
            person("medicaid_slcsp_relative_cost_index", period),
        )
        return base_per_enrollee * relative_index * payer_multiplier
