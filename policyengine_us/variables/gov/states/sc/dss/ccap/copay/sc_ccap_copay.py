from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.sc.dss.ccap.eligibility.sc_ccap_income_eligible import (
    family_annual_cents,
)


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
        if (2025, 1, 1) <= period.start < (2026, 10, 1) and has_input_for_period(
            spm_unit.simulation, "sc_ccap_countable_income", period
        ):
            # A monthly override in another home must not erase this home's fee.
            restored = family_annual_cents(spm_unit, period, parameters) / (
                100 * MONTHS_IN_YEAR
            )
            monthly_income = where(
                monthly_income == 0,
                restored.astype(monthly_income.dtype),
                monthly_income,
            )

        size = spm_unit("sc_ccap_family_size", period)
        max_size = int(p.max_family_size)
        # The family size is zero for homes in other states, and the scale starts at one.
        fee_scale_size = clip(size, 1, max_size)

        # Family-level copay exemptions (Section 3.4.2, p.108).
        # Head Start copay waiver is per-child, handled below.
        protective = spm_unit("sc_ccap_protective_services", period)
        # Enrollment defaults to reported receipt unless this family
        # supplied its own override, including an explicit denial.
        enrollment = "is_tanf_enrolled"
        is_tanf = spm_unit(enrollment, period) | (
            spm_unit("receives_tanf", period) & ~reported(spm_unit, enrollment, period)
        )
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

        # Head Start children have no copay (Section 2.15), and the exempt
        # families above pay none. Count the other eligible children in care
        # who meet the activity and care hours requirements.
        is_head_start = person("is_enrolled_in_head_start", period.this_year)
        in_care = person("sc_ccap_in_care", period)
        income_eligible = spm_unit("sc_ccap_income_eligible", period)
        activity_and_care = person("sc_ccap_activity_and_care_eligible", period)
        num_paying = where(
            income_eligible,
            spm_unit.sum(is_eligible & ~is_head_start & in_care & activity_and_care),
            0,
        )
        uncapped_monthly = (
            weekly_copay_per_child * num_paying * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
        )
        # Cap total family copay at 2% of monthly income.
        if period.start.year >= 2025:
            monthly_income = max_(monthly_income, 0)
        monthly_income_cap = monthly_income * p.income_cap_rate
        monthly_copay = min_(uncapped_monthly, monthly_income_cap)
        return where(exempt, 0, monthly_copay)
