from policyengine_us.model_api import *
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
    earnings = [max_(person(source, period), 0) for source in sources]
    return sum(earnings)


def works_full_time(person, period, parameters):
    """Whether a person works 100 hours a month or more.

    The limit is compared in weekly hours, as the nearest 32-bit number, because the
    hours are stored that way. Hours that are stored below the limit stay below it.
    """
    limit = parameters(period).gov.states.ms.dhs.tanf.unemployed_parent_hours
    weekly_limit = np.float32(limit * MONTHS_IN_YEAR / WEEKS_IN_YEAR)
    return person("weekly_hours_worked", period.this_year) >= weekly_limit


def has_another_child(person, period, children):
    """Whether a unit has a child under 18 besides ``children`` and their own children."""
    first, second = co_resident_parent_indices(person, period.this_year)
    another = (
        person("is_related_to_head_or_spouse", period.this_year)
        & person("ms_tanf_meets_child_age_limit", period)
        & ~children
        & ~((first >= 0) & children[first])
        & ~((second >= 0) & children[second])
    )
    return person.spm_unit.any(another)


class ms_tanf_is_deprived_of_parental_support(Variable):
    value_type = bool
    entity = Person
    label = "Deprived of parental support under Mississippi TANF"
    documentation = (
        "False only for a child whose parent_1_id and parent_2_id name two parents "
        "in the home who can both work, when the parent with the higher earnings "
        "works 100 hours a month or more. Hours come from weekly_hours_worked. "
        "Earnings are wages and business profits, and a business loss doesn't lower "
        "them. By law, the main earner is the parent who earned more in the 24 months "
        "before the application. The model doesn't read the pay of those months. So it "
        "uses this only when the ids bring in a parent who is marked as not related, "
        "and both parents work 100 hours or more or both work less. Then a child for "
        "whom it is false leaves the case if another child still qualifies, and "
        "otherwise the family isn't eligible. For any other two parents whom the ids "
        "name and who can both work, ms_tanf_case_is_unsettled is true."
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
        first, second = co_resident_parent_indices(person, year)
        able = can_work(person, period, parameters)
        earnings = earnings_before_losses(person, period, parameters)
        full_time = works_full_time(person, period, parameters)
        main_earner_works_full_time = select(
            [earnings[first] > earnings[second], earnings[second] > earnings[first]],
            [full_time[first], full_time[second]],
            default=full_time[first] & full_time[second],
        )
        both_can_work = (first >= 0) & (second >= 0) & able[first] & able[second]
        return ~(both_can_work & main_earner_works_full_time)
