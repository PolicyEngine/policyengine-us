from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class sc_ccap_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "South Carolina CCAP monthly family copay"
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = (
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=203",
        # PDF pages 86, 108, 182
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=86",
        "https://www.scchildcare.org/media/n3qmcb5u/sc-child-care-scholarship-program-fee-scale-2023-2024.pdf#page=1",
        "https://www.scchildcare.org/media/ih2mrjw5/fee-scale-2025-2026.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.copay
        monthly_income = spm_unit("sc_ccap_countable_income", period)

        size = spm_unit("sc_ccap_family_size", period)
        max_size = int(p.max_family_size)
        # The family size is zero for homes in other states, and the scale starts at one.
        fee_scale_size = clip(size, 1, max_size)

        # Family-level copay exemptions (Section 3.4.2, p.108).
        # Head Start copay waiver is per-child, handled below.
        protective = spm_unit("sc_ccap_protective_services", period)
        is_tanf = spm_unit("is_tanf_enrolled", period)
        p_elig = parameters(period).gov.states.sc.dss.ccap.eligibility
        person = spm_unit.members
        is_disabled = person("is_disabled", period.this_year)
        is_young = person("age", period.this_year) < p_elig.disabled_child_age_limit
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        has_disabled_child = spm_unit.any(is_disabled & is_young & is_dependent)
        # The protective services definition includes a child under court
        # supervision (Section 2.4, p.65; CCDF Plan 2.2.2(f), 3.3.1(vi)).
        is_eligible = person("sc_ccap_eligible_child", period)
        court_supervision = person("is_under_court_supervision", period.this_year)
        has_court_child = (
            spm_unit.any(is_eligible & court_supervision)
            & p.court_supervision_exempt_in_effect
        )

        if p.fpg_exempt_in_effect:
            limits = p.income_limits[fee_scale_size]
            tier = np.zeros_like(size, dtype=int)
            # Advance only if the next band exists. Eligibility is checked
            # separately, so income above the row stays in its highest band.
            for i in range(1, len(p.weekly_amounts.thresholds)):
                above_limit = monthly_income > limits[str(i - 1)]
                tier += above_limit & (limits[str(i)] > 0)
        else:
            # Earlier scales use fixed shares of state median income.
            state = spm_unit.household("state_code_str", period)
            tier = np.ones_like(size, dtype=int)
            tier_count = len(p.smi_tier_ratios.thresholds)
            monthly_smi = (
                smi(fee_scale_size, state, period, parameters) / MONTHS_IN_YEAR
            )
            for i in range(1, tier_count):
                ratio = p.smi_tier_ratios.calc(i)
                threshold = np.floor(monthly_smi * ratio + 0.5)
                tier = tier + (monthly_income > threshold).astype(int)

        exempt = protective | is_tanf | has_disabled_child | has_court_child
        weekly_copay_per_child = p.weekly_amounts.calc(tier)

        # Head Start children have no copay (Section 2.15); only count
        # non-Head-Start eligible children for the copay calculation.
        # Non-Head-Start children are only covered when the unit qualifies
        # through the standard or protective pathway (income + activity
        # or protective services).  Head Start-only units pay $0.
        is_head_start = person("is_enrolled_in_head_start", period.this_year)
        # Reported care days or hours establish participation independently
        # of the missing-hours pricing fallback.
        weekly_hours = person("childcare_hours_per_week", period.this_year)
        daily_hours = person("childcare_hours_per_day", period.this_year)
        monthly_days = person("childcare_attending_days_per_month", period.this_year)
        weekly_days = person("childcare_days_per_week", period.this_year)
        in_care = (
            (weekly_hours > 0)
            | (daily_hours > 0)
            | (monthly_days > 0)
            | (weekly_days > 0)
        )
        income_eligible = spm_unit("sc_ccap_income_eligible", period)
        activity_eligible = spm_unit("sc_ccap_activity_eligible", period)
        covers_non_hs = (income_eligible & activity_eligible) | protective
        num_paying = where(
            covers_non_hs,
            spm_unit.sum(is_eligible & ~is_head_start & in_care),
            0,
        )
        uncapped_monthly = (
            weekly_copay_per_child * num_paying * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
        )
        # Cap total family copay at 2% of monthly income.
        monthly_income_cap = monthly_income * p.income_cap_rate
        monthly_copay = min_(uncapped_monthly, monthly_income_cap)
        return where(exempt, 0, monthly_copay)
