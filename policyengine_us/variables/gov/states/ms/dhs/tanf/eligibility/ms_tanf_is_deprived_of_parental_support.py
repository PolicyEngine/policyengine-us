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


def able_parents_work_full_time(person, period, parameters, one, other):
    """Whether two parents can both work and the main earner does so full time.

    ``one`` and ``other`` are the rows of the two parents, and -1 is nobody. The main
    earner is the parent with the higher earnings. If they earn the same, it is the
    one with fewer hours.
    """
    limit = parameters(period).gov.states.ms.dhs.tanf.unemployed_parent_hours
    able = can_work(person, period, parameters)
    earnings = earnings_before_losses(person, period, parameters)
    hours = monthly_hours_worked(person, period)
    main_earner_hours = select(
        [earnings[one] > earnings[other], earnings[other] > earnings[one]],
        [hours[one], hours[other]],
        default=min_(hours[one], hours[other]),
    )
    return (
        (one >= 0)
        & (other >= 0)
        & able[one]
        & able[other]
        & is_at_most(limit, main_earner_hours)
    )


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
        "them. The model reads this only when the ids bring in a parent who is "
        "marked as not related. Then a child for whom it is false leaves the case if "
        "another child still qualifies, and otherwise the family isn't eligible. "
        "The model doesn't test the hours of other parents: "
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
        first, second = co_resident_parent_indices(person, year)
        return ~able_parents_work_full_time(person, period, parameters, first, second)
