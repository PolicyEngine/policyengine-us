from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class wv_works_has_specified_relative(Variable):
    value_type = bool
    entity = Person
    label = "Lives with a West Virginia WORKS specified relative"
    definition_period = MONTH
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=335"
    defined_for = StateCode.WV
    documentation = (
        "Uses co-resident parent links when supplied. With unknown parent links "
        "the model presumes an older adult in the SPM unit is a specified relative. "
        "Supply this flag when the child's caretaker relationship is known."
    )

    def formula(person, period, parameters):
        year = period.this_year
        parent_1, parent_2 = co_resident_parent_indices(person, year)
        has_parent = (parent_1 >= 0) | (parent_2 >= 0)
        age = person("age", year)
        oldest = person.spm_unit.max(age)
        adult_age = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        presumed_relative = (oldest >= adult_age) & (oldest > age)
        return where(has_parent_ids(person, year), has_parent, presumed_relative)
