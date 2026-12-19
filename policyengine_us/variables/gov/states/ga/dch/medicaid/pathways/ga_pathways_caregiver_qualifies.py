from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_any,
)


class ga_pathways_caregiver_qualifies(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    label = "Georgia Pathways parent or legal guardian caring for a qualifying child"
    documentation = (
        "A parent or legal guardian primarily responsible for the daily care of a "
        "child under six who receives Medicaid or CHIP or applies with the adult. The model "
        "uses reported Medicaid or CHIP enrollment and parent identifiers, with tax-unit "
        "parent inference when identifiers are missing. Set this input for joint "
        "applications, legal guardianship or when the inferred parent is not the primary caregiver."
    )
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2256/",
        # PDF pages 18-19
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ga-pthwys-to-cvrge-wftc-overlay-09252026.pdf#page=18",
    )

    def formula_2025_10(person, period, parameters):
        p = parameters(period).gov.states.ga.dch.medicaid.pathways
        under_age = person("monthly_age", period) < p.caregiver_child_age_limit
        enrolled = person("receives_medicaid", period.this_year) | person(
            "has_chip_health_coverage_at_interview", period.this_year
        )
        return is_parent_of_any(person, period.this_year, under_age & enrolled)
