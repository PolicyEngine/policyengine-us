from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.costs.per_capita_cost_helpers import (
    MedicaidPerEnrolleeCosts,
)


class or_healthier_oregon_cost_if_enrolled(Variable):
    value_type = float
    entity = Person
    label = "Per-enrollee Oregon Healthier Oregon cost by Medicaid cost group"
    unit = USD
    definition_period = YEAR
    defined_for = "or_healthier_oregon_eligible"
    reference = (
        "https://www.oregon.gov/oha/hsd/ohp/pages/healthier-oregon.aspx",
        # PDF pages 1, 3: long-term services and supports from July 2022.
        "https://www.oregon.gov/odhs/transmittals/APDTransmittals/im22058.pdf#page=1",
        # Long-term services and supports in September 2026.
        "https://www.oregon.gov/odhs/transmittals/APDTransmittals/pt26011.pdf#page=4",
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
    Uses Medicaid's primary cost for the person's medicaid_cost_group,
    without Medicare, employer coverage or local insurance adjustments.
    The group counts long-term care, which Healthier Oregon covers under
    Medicaid's financial and service rules.
    """

    def formula(person, period, parameters):
        group = person("medicaid_cost_group", period)
        p = parameters(period).calibration.gov.hhs.medicaid.per_enrollee
        costs = MedicaidPerEnrolleeCosts(p, "OR")
        return costs.primary_cost(group)
