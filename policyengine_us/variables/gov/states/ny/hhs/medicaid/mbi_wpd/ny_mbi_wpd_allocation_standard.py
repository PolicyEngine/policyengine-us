from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.hhs.medicaid.mbi_wpd._ny_mbi_wpd_budget import (
    monthly_limit,
)


class ny_mbi_wpd_allocation_standard(Variable):
    value_type = float
    entity = Person
    label = "New York MBI-WPD child allocation and spouse deeming threshold"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # PDF pages 135-138,154
        "https://www.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=135",
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/gis/26ma05_att1.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.limit.income
        # From 2023 NY indexes both medically needy standards to the FPL.
        rate = p.fpg_rate.NY
        if rate == 0:
            return p.couple.NY - p.individual.NY
        couple = monthly_limit(person, period, parameters, 2, rate)
        single = monthly_limit(person, period, parameters, 1, rate)
        return couple - single
