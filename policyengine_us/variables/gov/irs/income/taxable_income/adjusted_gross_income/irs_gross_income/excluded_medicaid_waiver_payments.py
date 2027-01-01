from policyengine_us.model_api import *


class excluded_medicaid_waiver_payments(Variable):
    value_type = float
    entity = Person
    label = "Medicaid waiver payments excluded from gross income"
    unit = USD
    documentation = (
        "Qualified Medicaid waiver payments excluded from federal gross "
        "income (Schedule 1 line 8s), limited to the wages they are part of. "
        "Those wages leave out any Colorado or Maryland FAMLI premium the employer "
        "pays for the worker, which is separate, taxable pay."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s131/",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
        "https://www.irs.gov/instructions/i1040gi",  # Schedule 1 line 8s
        "https://www.irs.gov/pub/irs-drop/rr-25-04.pdf#page=28",
    )

    def formula(person, period, parameters):
        # Schedule 1 line 8s subtracts the nontaxable payments included on
        # Form 1040 line 1a or 1d. The payments are part of employment
        # income, so the subtraction cannot exceed the wages that remain
        # after pre-tax payroll deductions. An employer's payment of the
        # worker's FAMLI contribution is additional compensation (Rev.
        # Rul. 2025-4, holding 5), not part of the waiver payment.
        payments = person("qualified_medicaid_waiver_payments", period)
        pickup = person("md_famli_employer_pickup", period) + person(
            "co_famli_employer_pickup", period
        )
        wages = person("irs_employment_income", period) - pickup
        return min_(payments, wages)
