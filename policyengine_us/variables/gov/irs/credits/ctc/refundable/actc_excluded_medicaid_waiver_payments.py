from policyengine_us.model_api import *


class actc_excluded_medicaid_waiver_payments(Variable):
    value_type = float
    entity = Person
    label = (
        "Excluded Medicaid waiver payments left out of earned income for the "
        "additional child tax credit"
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.irs.gov/individuals/certain-medicaid-waiver-payments-may-be-excludable-from-income",
        "https://www.irs.gov/instructions/i1040s8",
    )

    def formula(person, period, parameters):
        # Schedule 8812 Earned Income Worksheet line 4 subtracts the
        # Schedule 1 line 8s exclusion unless the person chooses to include
        # all of the payments in earned income.
        excluded = person("excluded_medicaid_waiver_payments", period)
        elects = person("elects_medicaid_waiver_payments_in_actc_earned_income", period)
        return excluded * ~elects
