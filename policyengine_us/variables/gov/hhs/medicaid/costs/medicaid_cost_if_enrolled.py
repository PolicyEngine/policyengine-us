from policyengine_us.model_api import *


class medicaid_cost_if_enrolled(Variable):
    value_type = float
    entity = Person
    label = "Medicaid cost if enrolled"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Annual full-benefit Medicaid cost if enrolled, anchored to state-by-"
        "cost-group MACPAC FY 2023 full-year equivalent (FYE) per-enrollee "
        "spending (Exhibit 22), MedPAC-MACPAC non-institutional and non-LTSS "
        "Medicare dual wraparound benchmarks (Exhibits 16, 18, 19, and 29; "
        "MACStats Exhibits 19 and 20), and unwinding-bridged CMS NHE "
        "medical-cost growth. Assigned by policy-invariant trait group "
        "(medicaid_cost_group) so legal pathway reclassification never "
        "changes expected medical cost. In dataset mode, allocates each "
        "(state, cost_group) anchor across ages and rating areas using "
        "medicaid_slcsp_cost_index_filled normalized by the frozen baseline "
        "cell mean (medicaid_slcsp_group_average_cost_index); in household "
        "mode, the normalized index is 1.0, isolating each person's valuation."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#a_25",
        # PDF pages 64-65, 69-71
        "https://www.macpac.gov/wp-content/uploads/2026/02/MACSTATS_Feb2026_WEB_508.pdf#page=64",
        # PDF pages 38, 43-44, 64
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
        medicare_dual_cost = (
            p.medicare_dual_non_ltss.medicare_premiums
            + p.medicare_dual_non_ltss.acute_wraparound * state_ratio
        )
        ltss_cost = p.institutional_ltss * state_ratio

        base_per_enrollee = select(
            [
                cost_group == groups.LTSS,
                cost_group == groups.MEDICARE_DUAL_NON_LTSS,
                cost_group == groups.DISABLED_NON_MEDICARE,
                cost_group == groups.CHILD,
                cost_group == groups.ADULT_PARENT_OR_PREGNANT,
                cost_group == groups.ADULT_OTHER,
            ],
            [
                ltss_cost,
                medicare_dual_cost,
                disabled_cost,
                child_cost,
                parent_or_pregnant_cost,
                other_adult_cost,
            ],
            default=other_adult_cost,
        )

        cost_index = person("medicaid_slcsp_cost_index_filled", period)
        group_average_index = person("medicaid_slcsp_group_average_cost_index", period)
        relative_index = np.divide(
            cost_index,
            group_average_index,
            out=np.ones_like(cost_index, dtype=float),
            where=(group_average_index > 0) & (cost_index > 0),
        )
        return base_per_enrollee * relative_index
