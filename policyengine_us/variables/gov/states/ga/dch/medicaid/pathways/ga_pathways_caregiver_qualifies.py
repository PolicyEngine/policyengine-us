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
        "child under six who receives Medicaid or CHIP or applies with the adult. "
        "The calculation counts a child reported as enrolled in Medicaid or CHIP. "
        "It finds the parent from the child's parent identifiers or, for a child "
        "without them, from own_children_in_household for an adult in the same tax "
        "unit; living together is not enough. It counts both parents of a child, "
        "because no input says who mainly provides the daily care. Enter this "
        "variable for a joint application, for a legal guardian, or to leave out a "
        "parent who is not the main caregiver. When entering it for one person, "
        "enter it for everyone in the simulation: anyone left out counts as false."
    )
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2256/",
        # PDF pages 18-19
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ga-pthwys-to-cvrge-wftc-overlay-09252026.pdf#page=18",
    )

    def formula_2025_10(person, period, parameters):
        p = parameters(period).gov.states.ga.dch.medicaid.pathways
        under_age = person("age_in_month", period) < p.caregiver_child_age_limit
        # Candidate: us-ga:medicaid-pathways-caregiver-child-chip until registered.
        enrolled = person("receives_medicaid", period.this_year) | person(
            "has_chip_health_coverage_at_interview", period.this_year
        )
        return is_parent_of_any(person, period.this_year, under_age & enrolled)
