from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ms_tanf_is_deprived_of_parental_support(Variable):
    value_type = bool
    entity = Person
    label = "Deprived of parental support under Mississippi TANF"
    documentation = (
        "False only for a child whose parent_1_id and parent_2_id name two parents "
        "in the home who can both work, when the parent with the higher wages works "
        "100 hours a month or more. Hours come from weekly_hours_worked, so parents "
        "without an entry count as working fewer, and so do parents without wages in "
        "the month. A stepparent isn't a legal parent, so name only the legal parent "
        "if one of the two is a stepparent. The model reads this only for a family "
        "that a relative has left, such as a grown child, because it doesn't test the "
        "hours of other parents."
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
        aged_threshold = parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        limit = parameters(period).gov.states.ms.dhs.tanf.unemployed_parent_hours
        first, second = co_resident_parent_indices(person, year)
        # SSI for age alone doesn't show that a parent can't work.
        can_work = ~(
            person("is_disabled", year)
            | person("is_blind", year)
            | (person("social_security_disability", year) > 0)
            | (
                person("ms_tanf_receives_ssi", period)
                & (person("age", year) < aged_threshold)
            )
        )
        wages = person("tanf_gross_earned_income", period)
        # Usual hours can come from an earlier job, so they count only for a parent
        # with wages in the month.
        usual_hours = (
            person("weekly_hours_worked", year) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        )
        hours = where(wages > 0, usual_hours, 0)
        main_earner_hours = select(
            [wages[first] > wages[second], wages[second] > wages[first]],
            [hours[first], hours[second]],
            default=min_(hours[first], hours[second]),
        )
        two_parents_who_can_work = (
            (first >= 0) & (second >= 0) & can_work[first] & can_work[second]
        )
        return ~(two_parents_who_can_work & (main_earner_hours >= limit))
