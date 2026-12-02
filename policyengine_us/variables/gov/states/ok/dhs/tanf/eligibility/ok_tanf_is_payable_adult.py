from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_any,
)


class ok_tanf_is_payable_adult(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Oklahoma TANF adult assistance unit member"
    documentation = (
        "Includes qualifying pregnant applicants and caretakers. When child "
        "parent links and parent status are unavailable, a tax-unit head or "
        "spouse beyond secondary-school child age proxies for a caretaker."
    )
    reference = "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2024-perms/24-10%20tanf%20circulation.pdf#page=22"
    defined_for = StateCode.OK

    def formula(person, period, parameters):
        year = period.this_year
        citizen_or_qualified = person("is_citizen_or_legal_immigrant", year)
        dependent_child = (
            person("ok_tanf_is_dependent_child", period) & citizen_or_qualified
        )
        parent = is_parent_of_any(person, year, dependent_child)
        # Parents may qualify when their only dependent child receives SSI.
        unlinked_child = dependent_child & ~has_parent_ids(person, year)
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit.student
        presumed_caretaker = (
            person.tax_unit.any(unlinked_child)
            & person("is_tax_unit_head_or_spouse", year)
            & (person("age", year) >= age_limit)
            & ~person("is_in_secondary_school", year)
        )
        caretaker = person.spm_unit.any(dependent_child) & (parent | presumed_caretaker)
        pregnant = person("is_pregnant", year)
        return (
            citizen_or_qualified
            & ~person("ok_tanf_receives_ssi", period)
            & (caretaker | pregnant)
        )
