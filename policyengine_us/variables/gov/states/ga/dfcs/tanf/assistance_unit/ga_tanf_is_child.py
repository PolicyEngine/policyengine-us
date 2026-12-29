from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.eligibility._deprivation import (
    is_second_parent_of,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ga_tanf_is_child(Variable):
    value_type = bool
    entity = Person
    label = "Child for Georgia TANF assistance unit and budgeting rules"
    definition_period = MONTH
    reference = "https://pamms.dhs.ga.gov/dfcs/tanf/1205/"
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        # Identify the child's role before applying the age limit. A sibling
        # who ages out does not become a parent for income deeming.
        first, second = co_resident_parent_indices(person, period.this_year)
        unit = person.spm_unit.reference_entity.members_entity_id
        parent_in_unit = ((first >= 0) & (unit[first] == unit)) | (
            (second >= 0) & (unit[second] == unit)
        )
        # An older sibling filing separately needs a parent link or a
        # dependency claim. A count of children cannot identify that sibling.
        tax_dependent = person("is_tax_unit_dependent", period.this_year) | person(
            "claimed_as_dependent_on_another_return", period.this_year
        )
        # An adult with a child of their own participates as a parent even
        # when claimed by a grandparent. A minor can still be a child in
        # their parent's case under Section 1205.
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        minor = person("age_in_month", period) < p.non_student
        # A partner on the return whom no entry names as a parent is one if a
        # child lives with both parents and nobody else can be the second.
        is_parent = person("is_parent", period.this_year) | is_second_parent_of(
            person, period.this_year, person("ga_tanf_child_age_eligible", period)
        )
        return (parent_in_unit & minor) | (
            (parent_in_unit | tax_dependent) & ~is_parent
        )
