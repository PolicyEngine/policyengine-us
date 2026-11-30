from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class part_d_lis_resource_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Resource eligible for the Medicare Part D low-income subsidy"
    documentation = (
        "Resources of the applicant and a spouse living with them are "
        "compared with the individual or couple limit, plus a burial "
        "allowance for each person who expects to use resources for burial. "
        "Use reported person-level equity when available. Otherwise assign "
        "the household's non-home real estate to the head, or to the oldest "
        "member when there is no head."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1395w-114#a_3_E",
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-B/part-423/subpart-P/section-423.773#p-423.773(d)(2)",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3405",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3410",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-418/subpart-D/section-418.3425",
        "https://secure.ssa.gov/poms.nsf/lnx/0603030020",
        "https://secure.ssa.gov/poms.nsf/lnx/0603030025",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.hhs.medicare.part_d.low_income_subsidy.eligibility.resources
        # A resource is worth at least nothing: an overdrawn account or
        # property worth less than its debt does not offset other resources.
        own = person.filled_array(0.0)
        for source in p.sources:
            own = own + max_(person(source, period), 0)
        if period.start.year < 2010:
            own = own + max_(
                person("part_d_lis_countable_life_insurance_value", period), 0
            )

        equity = person("part_d_lis_owned_real_estate_equity", period)
        reported_ownership = person.household.any(equity >= 0)
        qualifying_rental_equity = max_(
            person("part_d_lis_rental_equity_meeting_return_test", period), 0
        )
        qualifying_rental_equity = min_(qualifying_rental_equity, max_(equity, 0))
        # For household-only inputs, assign the amounts to one owner.
        is_household_head = person("is_household_head", period)
        has_household_head = person.household.any(is_household_head)
        age = person("age", period)
        holds_household_amount = where(
            has_household_head,
            person.get_rank(person.household, -age, condition=is_household_head) == 0,
            person.get_rank(person.household, -age) == 0,
        )
        household_amount = person.filled_array(0.0)
        for source in p.household_sources:
            household_amount = household_amount + max_(
                person.household(source, period), 0
            )
        own = own + where(
            reported_ownership,
            max_(equity, 0),
            holds_household_amount * household_amount,
        )
        spouse = _ssi_spouse_index(person, period)
        spouse_row = max_(spouse, 0)
        resources = own + where(spouse >= 0, own[spouse_row], 0)
        couple_qualifying_equity = qualifying_rental_equity + where(
            spouse >= 0, qualifying_rental_equity[spouse_row], 0
        )
        resources = resources - min_(
            couple_qualifying_equity, p.rental_property.equity_exclusion
        )
        burial = person("part_d_lis_expects_burial_use", period).astype(int)
        allowance_count = burial + where(spouse >= 0, burial[spouse_row], 0)
        limit = where(spouse >= 0, p.limit.couple, p.limit.individual)
        return resources <= limit + p.burial_exclusion * allowance_count
