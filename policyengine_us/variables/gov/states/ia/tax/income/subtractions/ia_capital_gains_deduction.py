from policyengine_us.model_api import *


class ia_capital_gains_deduction(Variable):
    value_type = float
    entity = Person
    label = "Iowa capital gains deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "IA 1040 Schedule 1, line 16, from 2023. Deductions for installment "
        "payments on sales made before 2023 (IA 100B to IA 100F) are not "
        "modeled."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/422.7.pdf#page=4",
        "https://www.legis.iowa.gov/docs/code/422.7.pdf#page=11",
        "https://revenue.iowa.gov/media/4435/download?inline=#page=74",
    )
    defined_for = StateCode.IA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.tax.income.subtractions.capital_gains
        stock_gain = max_(0, person("ia_employee_owner_stock_capital_gain", period))
        # Iowa Administrative Code 701-302.87(4), example 6: unrelated capital
        # losses do not reduce the farm deduction.
        farm_gain = max_(0, person("ia_farm_capital_gain", period))
        return p.employee_owner_stock_rate * stock_gain + farm_gain
