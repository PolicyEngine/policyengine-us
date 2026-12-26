from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._storage_error import (
    is_at_most,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def can_work(person, period, parameters):
    """Whether nothing shows that a person can't work."""
    year = period.this_year
    aged_threshold = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
    # SSI for age alone doesn't show that a parent can't work.
    return ~(
        person("is_disabled", year)
        | person("is_blind", year)
        | (person("social_security_disability", year) > 0)
        | (
            person("ms_tanf_receives_ssi", period)
            & (person("age", year) < aged_threshold)
        )
    )


def earnings_before_losses(person, period, parameters):
    """Wages and business profits. A business loss doesn't lower the wages."""
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    return sum(max_(person(source, period), 0) for source in sources)


def monthly_hours_worked(person, period):
    weekly_hours = person("weekly_hours_worked", period.this_year)
    return weekly_hours * WEEKS_IN_YEAR / MONTHS_IN_YEAR


class ms_tanf_is_deprived_of_parental_support(Variable):
    value_type = bool
    entity = Person
    label = "Deprived of parental support under Mississippi TANF"
    documentation = (
        "False only for a child whose parent_1_id and parent_2_id name two parents "
        "in the home who can both work, when the parent with the higher earnings "
        "works 100 hours a month or more. Hours come from weekly_hours_worked. "
        "Earnings are wages and business profits, and a business loss doesn't lower "
        "them. The model reads this only when the ids bring in a parent who is "
        "marked as not related. It doesn't test the hours of other parents: "
        "ms_tanf_case_is_unsettled is true for them."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        # Incapacity: PDF pages 205-207. Unemployed parent: PDF pages 228-229.
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=205",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=228",
    )

    def formula(person, period, parameters):
        year = period.this_year
        limit = parameters(period).gov.states.ms.dhs.tanf.unemployed_parent_hours
        first, second = co_resident_parent_indices(person, year)
        able = can_work(person, period, parameters)
        earnings = earnings_before_losses(person, period, parameters)
        hours = monthly_hours_worked(person, period)
        main_earner_hours = select(
            [earnings[first] > earnings[second], earnings[second] > earnings[first]],
            [hours[first], hours[second]],
            default=min_(hours[first], hours[second]),
        )
        two_parents_who_can_work = (
            (first >= 0) & (second >= 0) & able[first] & able[second]
        )
        works_full_time = is_at_most(limit, main_earner_hours)
        return ~(two_parents_who_can_work & works_full_time)
