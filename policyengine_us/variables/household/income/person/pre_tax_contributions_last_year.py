from policyengine_us.model_api import *


class pre_tax_contributions_last_year(Variable):
    value_type = float
    entity = Person
    label = "Pre-tax contributions last year"
    documentation = (
        "Prior-year payroll deductions that left wages out of gross income, "
        "such as elective deferrals to a 401(k) or 403(b) plan: the prior-year "
        "counterpart of pre_tax_contributions."
    )
    unit = USD
    definition_period = YEAR
