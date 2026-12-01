from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wi.dcf.works._applicants import (
    dependent_children,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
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
        children = dependent_children(person, period, parameters)
        custodial = linked_child_count(person, year, children) > 0
        # Without parent links every parent in the unit counts as custodial.
        return where(
            household_has_parent_ids(person, period.this_year),
            custodial,
            person("is_parent", period.this_year),
        )
