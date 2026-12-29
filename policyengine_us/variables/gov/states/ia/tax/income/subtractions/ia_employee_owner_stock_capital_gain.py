from policyengine_us.model_api import *


class ia_employee_owner_stock_capital_gain(Variable):
    value_type = float
    entity = Person
    label = "Iowa net capital gain from elected employee-owner capital stock"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Net capital gain from sales or exchanges of capital stock of the one "
        "qualified corporation an employee-owner elected under Iowa Code "
        "422.7(42), from 2023 (IA 100J, line 15, column C total). The stock "
        "must have been acquired while employed and on account of employment, "
        "owned for at least ten years and sold within fifteen years of the "
        "election. It includes elected stock received by inter vivos gift "
        "from a spouse who is the employee-owner."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/422.7.pdf#page=11",
        "https://revenue.iowa.gov/media/4396/download?inline=#page=2",
    )
    defined_for = "ia_income_tax_base_applies"
