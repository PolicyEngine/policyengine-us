from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.works.eligibility._wi_works_family import (
    parents_of,
    resident_parents,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_has_parent_ids,
)


class wi_works_custodial_parent(Variable):
    value_type = bool
    entity = Person
    label = "Wisconsin Works custodial parent"
    definition_period = MONTH
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/145",
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/141",
    )
    defined_for = StateCode.WI

    def formula(person, period, parameters):
        year = period.this_year
        dependent = person("wi_works_dependent_child", year)
        custodial = parents_of(dependent, resident_parents(person, year, dependent))
        return where(
            household_has_parent_ids(person, year),
            custodial,
            person("is_parent", year),
        )
