from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.hhs.medicaid.medically_needy.tx_medicaid_family_medically_needy_resources import (
    current_resources,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_parent_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_member_indices,
)


class tx_medicaid_family_medically_needy_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Texas medically needy family financial test for an initial month"
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        # PDF pages 53,124
        "https://fhb.hhs.texas.gov/sites/default/files/documents/twh-26-4.pdf#page=53",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-807",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-823",
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-827",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-843",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1220-limits",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1530-medical-dental-benefits",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.tx.hhs.medicaid.medically_needy.resource_limit
        year = period.this_year
        # A-1220 uses SNAP definitions and includes qualifying relatives
        # outside the MAGI unit. Family membership proxies the relationship.
        elderly_or_disabled = person("is_usda_elderly", year) | person(
            "is_usda_disabled", year
        )
        family = person.family.reference_entity.members_entity_id
        parents = medicaid_parent_indices(person, year)
        grandparents = tuple(
            where(parent >= 0, ancestor[parent], -1)
            for parent in parents
            for ancestor in parents
        )
        # A-221 and A-523.2.1. Explicit links can identify relatives in
        # different family units, including a child's grandparents.
        ancestors = parents + grandparents
        own = np.arange(person.count)
        relative = np.zeros(person.count, dtype=bool)
        for member in household_member_indices(person):
            related = family[member] == family
            for ancestor in ancestors:
                related = related | (ancestor == member) | (ancestor[member] == own)
                for other in ancestors:
                    related = related | ((ancestor >= 0) & (ancestor == other[member]))
            relative = relative | (
                (member >= 0) & (member != own) & related & elderly_or_disabled[member]
            )
        limit = where(relative, p.with_elderly_or_disabled_relative, p.standard)
        resources = current_resources(person, period, parameters)
        resource_test = person("is_pregnant", year) | (resources <= limit)
        spend_down = person("tx_medicaid_family_medically_needy_spend_down", period)
        expenses = person("medicaid_family_medically_needy_expenses", period)
        return resource_test & (expenses >= spend_down)
