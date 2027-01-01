from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.costs.per_capita_cost_helpers import (
    MedicaidPerEnrolleeCosts,
)


class wa_apple_health_cost_if_enrolled(Variable):
    value_type = float
    entity = Person
    label = "Per-enrollee Washington Apple Health cost by Medicaid cost group"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://www.hca.wa.gov/about-hca/programs-and-initiatives/apple-health-medicaid/apple-health-expansion",
        # Expansion doesn't cover long-term services and supports.
        "https://www.hca.wa.gov/assets/free-or-low-cost/apple-health-expansion-faq.pdf#page=4",
        # Kids get the categorically needy scope of care, with nursing
        # facility and personal care services.
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-501-0060",
        # PDF pages 15-16: personal care for children in state-funded CHIP.
        "https://www.dshs.wa.gov/sites/default/files/ALTSA/hcs/documents/LTCManual/Chapter%207a.pdf#page=15",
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
    Uses Medicaid's primary cost for the person's Medicaid cost group.
    Excludes individual adjustments for Medicare, employer coverage and
    local insurance costs, and for Expansion adults also long-term care
    receipt. Apple Health for Kids covers long-term care, so a child's
    price follows medicaid_cost_group. Expansion doesn't, so an adult's
    price follows medicaid_non_ltss_cost_group. Washington's separate,
    capped long-term care program for noncitizens isn't included.
    No household total includes this value. The model has no input for
    enrollment in Washington Apple Health.
    """

    def formula(person, period, parameters):
        p = parameters(period).calibration.gov.hhs.medicaid.per_enrollee
        costs = MedicaidPerEnrolleeCosts(p, "WA")
        kids_cost = costs.primary_cost(person("medicaid_cost_group", period))
        expansion_cost = costs.primary_cost(
            person("medicaid_non_ltss_cost_group", period)
        )
        return select(
            [
                person("wa_apple_health_kids_eligible", period),
                person("wa_apple_health_expansion_eligible", period),
            ],
            [kids_cost, expansion_cost],
            default=0,
        )
