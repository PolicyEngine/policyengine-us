from policyengine_us.model_api import *


class payroll_tax_gross_wages(Variable):
    value_type = float
    entity = Person
    label = "Gross wages and salaries for payroll taxes"
    documentation = (
        "Federal payroll-tax wages under IRC §3121(a), including elective "
        "401(k)/403(b) deferrals and the FAMLI employee contributions paid "
        "by the employer: Maryland's, and Colorado's from 2026."
    )

    definition_period = YEAR
    unit = USD

    def formula(person, period, parameters):
        employment_income = person("employment_income", period)
        fica_deductions = person("fica_pre_tax_contributions", period)
        pickup = person("md_famli_employer_pickup", period)
        # Notice 2026-6, footnote 2: pickup relief ends after 2025.
        if period.start.year >= 2026:
            pickup = pickup + person("co_famli_employer_pickup", period)
        return max_(0, employment_income - fica_deductions) + pickup
