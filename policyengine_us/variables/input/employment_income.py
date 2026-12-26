from policyengine_us.model_api import *


class employment_income(Variable):
    value_type = float
    entity = Person
    label = "employment income"
    documentation = (
        "Gross wages and salaries, including tips and commissions, before "
        "pre-tax payroll deductions such as traditional elective retirement "
        "deferrals. Federal taxable wages are irs_employment_income. "
        "For income tax, leave out pay excluded from gross income that has "
        "no separate input, such as combat-zone pay (IRC 112) and a minister's "
        "housing allowance (IRC 107(2)). Payroll taxes and benefit programs "
        "also use this amount and may count that pay."
    )
    unit = USD
    definition_period = YEAR
    adds = [
        "employment_income_before_lsr",
        "employment_income_behavioral_response",
        "employer_payroll_tax_fixed_employer_cost_change",
    ]
    reference = "https://uscode.house.gov/us/usc/t26/s3401/#a"
