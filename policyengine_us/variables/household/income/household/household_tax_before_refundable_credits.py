from policyengine_us.model_api import *


class household_tax_before_refundable_credits(Variable):
    value_type = float
    entity = Household
    label = "total tax before refundable credits"
    documentation = "Total tax liability before refundable credits."
    unit = USD
    definition_period = YEAR
    adds = [
        "employee_payroll_tax",
        "self_employment_tax",
        "individual_shared_responsibility_payment",
        "income_tax_before_refundable_credits",
        "dependent_income_tax",
        "flat_tax",
        "household_state_tax_before_refundable_credits",
        "local_income_tax_before_refundable_credits",
        "local_occupational_tax",
    ]
