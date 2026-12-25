from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.costs.medicaid_group import (
    MedicaidGroup,
)
from policyengine_us.variables.gov.hhs.medicaid.costs.per_capita_cost_helpers import (
    MedicaidPerEnrolleeCosts,
)


class wa_apple_health_cost_if_enrolled(Variable):
    value_type = float
    entity = Person
    label = "Per-enrollee Washington Apple Health cost by eligibility group"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://www.hca.wa.gov/about-hca/programs-and-initiatives/apple-health-medicaid/apple-health-expansion",
        # PDF pages 69-71
        "https://www.macpac.gov/wp-content/uploads/2026/12/MACSTATS_Dec2026_WEB-508.pdf#page=69",
        # PDF pages 69-71, for the 2023 prices that earlier years are scaled from.
        "https://www.macpac.gov/wp-content/uploads/2026/02/MACSTATS_Feb2026_WEB_508.pdf#page=69",
    )
    documentation = """
    Annual value of full coverage using state Medicaid spending per full-year
    equivalent enrollee with full benefits (MACStats Exhibit 22), projected
    with Medicaid's health spending index after 2024 and scaled back with
    national health spending before 2023.
    Excludes individual adjustments for Medicare, employer coverage,
    long-term care receipt and local insurance costs.
    """

    def formula(person, period, parameters):
        group = person("wa_apple_health_group", period)
        p = parameters(period).calibration.gov.hhs.medicaid.per_enrollee
        costs = MedicaidPerEnrolleeCosts(p, "WA")
        return select(
            [group == MedicaidGroup.CHILD, group == MedicaidGroup.EXPANSION_ADULT],
            [costs.child, costs.new_adult],
            default=0,
        )
