from policyengine_us.model_api import *


class excluded_medicaid_waiver_payments(Variable):
    value_type = float
    entity = Person
    label = "Medicaid waiver payments excluded from gross income"
    unit = USD
    documentation = (
        "Qualified Medicaid waiver payments excluded from federal gross "
        "income (Schedule 1 line 8s), limited to the wages they are part of."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/131",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
        "https://www.irs.gov/instructions/i1040gi",  # Schedule 1 line 8s
    )

    def formula(person, period, parameters):
        # Schedule 1 line 8s subtracts the nontaxable payments included on
        # Form 1040 line 1a or 1d. The payments are part of employment
        # income, so the subtraction cannot exceed the wages that remain
        # after pre-tax payroll deductions.
        payments = person("qualified_medicaid_waiver_payments", period)
        wages = person("irs_employment_income", period)
        return min_(payments, wages)
