from policyengine_us.model_api import *


class or_wfhdc_household_size(Variable):
    value_type = int
    entity = TaxUnit
    label = "Household size for the Oregon working family household and dependent care credit"
    definition_period = YEAR
    defined_for = StateCode.OR
    reference = (
        "https://www.oregon.gov/dor/forms/FormsPubs/schedule-or-wfhdc-inst_101-195-1_2019.pdf#page=6",
        "https://www.oregon.gov/dor/forms/FormsPubs/schedule-or-wfhdc-inst_101-195-1_2025.pdf#page=6",
        "https://www.oregonlegislature.gov/bills_laws/archive/2017ors315.pdf#page=30",
        "https://www.oregonlegislature.gov/bills_laws/ors/ors315.html",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["or"].tax.income.credits.wfhdc
        size = tax_unit("tax_unit_size", period)
        if not p.unrelated_dependents_in_household:
            # Schedule OR-WFHDC, line 14: a dependent who isn't related by blood,
            # marriage or adoption counts only as a qualifying individual. Under
            # 26 USC 21(b)(1) and 152(c)(2), that is someone who can't care for
            # themselves. A partner's child under 13 isn't one.
            person = tax_unit.members
            excluded = (
                ~person("is_related_to_head_or_spouse", period)
                & ~person("is_disabled", period)
                & ~person("is_incapable_of_self_care", period)
            )
            # Schedule OR-WFHDC (2019 line 19, 2024 and 2025 line 14).
            # tax_unit_size already includes a resident child whose exemption
            # was released (2025 line 12). Count overlapping exclusions once.
            resident = person(
                "eitc_child_lived_with_taxpayer_more_than_half_year", period
            )
            released_child = (
                person("claimed_as_dependent_on_another_return", period)
                & ~person("is_tax_unit_head_or_spouse", period)
                & (person("age", period) <= p.child_age_limit)
            )
            left_out = (person("is_tax_unit_dependent", period) | released_child) & (
                excluded | ~resident
            )
            size = size - tax_unit.sum(left_out)
        # ORS 315.264(3)
        return min_(size, p.max_household_size)
