from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.tafi.eligibility.id_tafi_age import (
    age_in_tafi_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


class id_tafi_has_other_children(Variable):
    value_type = bool
    entity = Person
    label = "Applicant has other children for Idaho TAFI"
    documentation = (
        "Include children living elsewhere. Supply this when parent links and "
        "the same-family minor fallback do not establish parenthood correctly."
    )
    definition_period = MONTH
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=10"
    )

    def formula_2021_07_01(person, period, parameters):
        year = period.this_year
        limit = parameters(
            period
        ).gov.states.id.tafi.eligibility.dependent_child_age_limit
        ages = age_in_tafi_month(person, period)
        # With no link, infer a parent only for a lone adult in the family.
        adult = ages >= limit
        unlinked_minor = (ages >= 0) & ~adult & ~has_parent_ids(person, year)
        inferred = (
            adult & (person.family.sum(adult) == 1) & person.family.any(unlinked_minor)
        )
        return person("is_parent", year) | inferred
