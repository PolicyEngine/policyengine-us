from policyengine_us.model_api import *


class eitc_elected_medicaid_waiver_payments(Variable):
    value_type = float
    entity = Person
    label = "Excluded Medicaid waiver payments counted as earned income for the EITC"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.irs.gov/individuals/certain-medicaid-waiver-payments-may-be-excludable-from-income",
        "https://www.irs.gov/instructions/i1040gi",
        "https://www.irs.gov/instructions/i1040s8",
    )

    def formula(person, period, parameters):
        # The EIC worksheet (Form 1040 line 27a instructions, step 5, line 2)
        # and the Schedule 8812 Earned Income Worksheet (line 4) remove the
        # Schedule 1 line 8s exclusion unless the filer chooses to include
        # the payments, all or none, in earned income.
        payments = person("qualified_medicaid_waiver_payments", period)
        elects = person("elects_medicaid_waiver_payments_in_earned_income", period)
        return payments * elects
