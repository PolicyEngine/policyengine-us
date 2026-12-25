from policyengine_us.model_api import *


class elects_medicaid_waiver_payments_in_actc_earned_income(Variable):
    value_type = bool
    entity = Person
    label = (
        "Elects to include excluded Medicaid waiver payments in earned income "
        "for the additional child tax credit"
    )
    documentation = (
        "Whether the person counts all of their qualified Medicaid waiver "
        "payments, excluded from gross income, as earned income on the "
        "Schedule 8812 Earned Income Worksheet (line 4). That worksheet asks "
        "separately from the EIC worksheet; this follows the EITC election "
        "unless set directly. Electing puts the payments on Form 1040 line "
        "1d, so they also count for the child and dependent care credit. "
        "Spouses filing jointly can choose differently."
    )
    definition_period = YEAR
    reference = (
        # Q&A 9: include all, but not part, of the payments for the EIC or ACTC.
        "https://www.irs.gov/individuals/certain-medicaid-waiver-payments-may-be-excludable-from-income",
        "https://www.irs.gov/instructions/i1040s8",
    )

    def formula(person, period, parameters):
        return person("elects_medicaid_waiver_payments_in_earned_income", period)
