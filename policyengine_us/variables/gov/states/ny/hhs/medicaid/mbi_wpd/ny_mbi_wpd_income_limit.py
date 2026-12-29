from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.hhs.medicaid.mbi_wpd._ny_mbi_wpd_budget import (
    budget_income,
    monthly_limit,
    spouse_income,
)


class ny_mbi_wpd_income_limit(Variable):
    value_type = float
    entity = Person
    label = (
        "New York MBI-WPD income limit after determining whether the spouse is included"
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/SOS/366",
        # PDF pages 135,154,159
        "https://www.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=135",
        "https://www.health.ny.gov/health_care/medicaid/publications/docs/gis/26ma05_att1.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.hhs.medicaid.mbi_wpd
        couple, _, _, _ = spouse_income(
            person, period, *budget_income(person, period, parameters)
        )
        return monthly_limit(
            person, period, parameters, where(couple, 2, 1), p.income_limit
        )
