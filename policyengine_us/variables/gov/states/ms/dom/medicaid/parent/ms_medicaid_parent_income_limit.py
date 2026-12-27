from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ms_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Mississippi Medicaid parent income limit"
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.MS
    reference = (
        # PDF pages 1-10.
        "https://medicaid.ms.gov/wp-content/uploads/2026/03/Appendix-A-3-MAGI-Income-Limits.-2014-to-present.pdf#page=1",
        "https://www.medicaid.ms.gov/sites/dom/files/State%20Plan/Section-8-MAGI-updated-12.14.23.pdf#page=3",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-603.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.dom.medicaid.parent.income_limit
        size = person("medicaid_household_size", period)
        capped_size = min_(size, p.max_household_size).astype(int)
        reference_instant = period.start.offset(
            int(p.annual_reference_month) - 1, "month"
        )
        published = parameters(reference_instant).gov.states.ms.dom.medicaid.parent
        monthly_limit = published.income_limit.amount[capped_size]
        state_group = person.household("state_group_str", period)
        annual_fpg = fpg(size, state_group, period, parameters)

        # The state plan (S14-1) specifies a fixed base increment for each
        # additional person. Extend the combined table by that increment
        # and by the change in the rounded five-percent MAGI disregard.
        # Appendix A-3 for 2026 adds the same two parts for sizes 9 to 20.
        disregard_rate = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.parent.fpl_disregard
        capped_fpg = fpg(capped_size, state_group, period, parameters)
        # Every parent amount for 2017 to 2026 in Appendix A-3 fits this order:
        # round the monthly guideline up to a whole dollar, then take five
        # percent and round to the nearest dollar.
        monthly_fpg = np.ceil(annual_fpg / MONTHS_IN_YEAR)
        capped_monthly_fpg = np.ceil(capped_fpg / MONTHS_IN_YEAR)
        disregard = np.floor(monthly_fpg * disregard_rate + 0.5)
        capped_disregard = np.floor(capped_monthly_fpg * disregard_rate + 0.5)
        monthly_limit = (
            monthly_limit
            + (size - capped_size) * published.income_limit.additional_person
            + disregard
            - capped_disregard
        )

        # COE-075's combined column already includes the five-point disregard.
        # Normalize the whole-dollar limit. The shared financial helper's
        # ceiling is then idempotent.
        # Annual comparisons use the current year's March table, not the
        # prior-year table legally applicable in January and February.
        return monthly_limit * MONTHS_IN_YEAR / annual_fpg
