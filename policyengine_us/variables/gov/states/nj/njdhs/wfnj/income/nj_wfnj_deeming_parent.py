from policyengine_us.model_api import *


from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
    unlinked_parent,
)


class nj_wfnj_deeming_parent(Variable):
    value_type = bool
    entity = Person
    label = "New Jersey WFNJ parent or spouse whose income is deemed because of immigration status"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=109"  # N.J.A.C. 10:90-3.12(d)

    def formula(person, period, parameters):
        year = period.this_year
        immigration_eligible = person("nj_wfnj_immigration_status_eligible", period)
        age = person("age", year)
        in_unit = person("nj_wfnj_unit_member", period)
        eligible_child = (age < 18) & in_unit
        linked = linked_child_count(person, year, eligible_child) > 0
        has_unlinked_child = person.spm_unit.any(
            eligible_child & ~has_parent_ids(person, year)
        )
        # If no parent is identified, use the adults in the SPM unit.
        presumed_parent = (age >= 18) & ~person.spm_unit.any(person("is_parent", year))
        parent = linked | (
            has_unlinked_child & (unlinked_parent(person, year) | presumed_parent)
        )
        spouse = person.marital_unit.any(in_unit)
        return ~immigration_eligible & (parent | spouse)
