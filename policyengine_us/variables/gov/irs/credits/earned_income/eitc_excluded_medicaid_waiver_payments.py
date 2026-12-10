from policyengine_us.model_api import *


class eitc_excluded_medicaid_waiver_payments(Variable):
    value_type = float
    entity = Person
    label = "Excluded Medicaid waiver payments left out of earned income for the EITC"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.irs.gov/individuals/certain-medicaid-waiver-payments-may-be-excludable-from-income",
        "https://www.irs.gov/instructions/i1040gi",
    )

    def formula(person, period, parameters):
        # The EIC worksheet (Form 1040 line 27a instructions, step 5) starts
        # from line 1z, which holds the payments, and line 2 subtracts the
        # Schedule 1 line 8s exclusion unless the person chooses to include
        # all of the payments in earned income (IRS Q&A 9).
        excluded = person("excluded_medicaid_waiver_payments", period)
        elects = person("elects_medicaid_waiver_payments_in_earned_income", period)
        return excluded * ~elects
