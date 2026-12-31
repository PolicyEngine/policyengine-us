from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.hhs.medicaid.mbi_wpd._ny_mbi_wpd_budget import (
    ssi_related,
)


class ny_mbi_wpd_child_allocation(Variable):
    value_type = float
    entity = Person
    label = "New York MBI-WPD allowance for a child outside the SSI-related budget"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # PDF pages 135-138,156
        "https://www.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=135",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ny.hhs.medicaid.mbi_wpd
        age = person("age_in_month", period)
        child = (age < p.child_age_limit) & ~ssi_related(person, period)
        amount = person("ny_mbi_wpd_allocation_standard", period)
        income = add(
            person, period, ["ny_mbi_wpd_earned_income", "ssi_unearned_income"]
        )
        return where(
            child & ~person("receives_ssi", period),
            max_(amount - max_(income, 0), 0),
            0,
        )
