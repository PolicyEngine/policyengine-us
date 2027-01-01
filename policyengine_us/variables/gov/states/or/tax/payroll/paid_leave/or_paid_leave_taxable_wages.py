from policyengine_us.model_api import *


class or_paid_leave_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Oregon paid leave taxable wages"
    documentation = (
        "Wages subject to Oregon Paid Leave contributions, including federal "
        "pre-tax payroll deductions. Oregon applies its own wage base in "
        "2023 and the Social Security contribution and benefit base from 2024."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        gov = parameters(period).gov
        p = gov.states["or"].tax.payroll.paid_leave
        cap = getattr(p, "taxable_wage_base", gov.irs.payroll.social_security.cap)
        return min_(max_(0, person("employment_income", period)), cap)


class employer_total_or_paid_leave_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Employer total Oregon paid leave taxable wages"
    documentation = (
        "Aggregate employer wages subject to Oregon Paid Leave contributions "
        "for employer-only payroll tax calculations. Supply the sum of wages "
        "capped separately for each worker. The default Social Security total "
        "can overstate covered payroll in 2023."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.OR

    def formula(person, period, parameters):
        return person("employer_total_taxable_earnings_for_social_security", period)
