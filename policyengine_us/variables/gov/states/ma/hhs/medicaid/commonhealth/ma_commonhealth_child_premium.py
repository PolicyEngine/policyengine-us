from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_premium import (
    masshealth,
)


class ma_commonhealth_child_premium(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.MA
    label = "Monthly premium for an enrolled MassHealth CommonHealth child"
    documentation = (
        "130 CMR 506.011(A)-(C) and (J). Use the modeled family as the "
        "premium billing family group. Above the child tiers use the "
        "individual's income level and the CommonHealth adult schedule. "
        "Allocate the capped child premium equally before individual credits."
    )
    reference = (
        # PDF pages 8-9, 11-12
        "https://www.mass.gov/doc/130-cmr-506000-masshealth-financial-requirements-4/download#page=8",
        # PDF pages 2-3
        "https://www.mass.gov/doc/eom-25-18-increase-in-premium-billing-amounts-for-2026-and-future-annual-premium-billing-amount-changes-beginning-in-2027-0/download#page=2",
    )

    def formula_2026(person, period, parameters):
        year = period.this_year
        eligible = person("ma_commonhealth_child_eligible", year)
        if not eligible.any():
            return 0
        category = person("medicaid_category_monthly", period)
        medicaid = (
            category == category.possible_values.MA_COMMONHEALTH_CHILD
        ) & person("medicaid_covered_in_month_if_enrolled", period)
        active = eligible & (
            (medicaid & person("medicaid_enrolled", year))
            | (person("is_chip_eligible_child", year) & person("chip_enrolled", year))
        )
        p = parameters(period).gov
        child = p.states.ma.hhs.medicaid.commonhealth.child
        common = p.hhs.medicaid.eligibility.categories.worker_buy_in.MA
        age = person("age", year)
        ratio = person("medicaid_income_level", year)
        # Even a sibling paying no premium can lower or waive the bill.
        lowest = person.family.min(where(age < common.min_age, ratio, np.inf))
        billable = (
            active
            & (age >= child.minimum_premium_age)
            & (age < common.min_age)
            & (lowest > common.premium_floor_fpl)
            & (
                period.start.month
                > person("ma_commonhealth_child_approval_month", year)
            )
            & ~person("is_pregnant", year)
            & ~person("ma_commonhealth_child_premium_exempt", period)
        )
        limits = child.tier_limits
        lower = ratio <= limits[-1]
        count = person.family.sum(billable & lower)
        tier = np.searchsorted(limits, min_(lowest, limits[-1]), side="left")
        rate = np.asarray(child.monthly_amounts)[tier]
        gross = rate * min_(count, child.maximum_children) / max_(count, 1)
        award = max_(person("ma_commonhealth_premium_assistance", period), 0)
        # The supplemental scale applies to children above 300% FPL only.
        high = masshealth(person, period, common, ratio)
        return where(billable, where(lower, max_(gross - award, 0), high), 0)
