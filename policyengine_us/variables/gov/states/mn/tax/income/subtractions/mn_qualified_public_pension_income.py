from policyengine_us.model_api import *


class mn_qualified_public_pension_income(Variable):
    value_type = float
    entity = Person
    label = "Minnesota qualified public pension income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0132#stat.290.0132.34",
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1qpen-25.pdf#page=2",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1qpen-26.pdf#page=2",
    )
    defined_for = StateCode.MN

    def formula_2023_01_01(person, period, parameters):
        pension = person("taxable_public_pension_income", period)
        covered = person(
            "taxable_public_pension_income_from_ss_covered_service", period
        )
        return max_(pension - max_(covered, 0), 0)
