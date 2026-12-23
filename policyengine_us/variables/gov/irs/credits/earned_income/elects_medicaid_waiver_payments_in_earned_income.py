from policyengine_us.model_api import *


class elects_medicaid_waiver_payments_in_earned_income(Variable):
    value_type = bool
    entity = Person
    label = "Elects to include excluded Medicaid waiver payments in earned income"
    documentation = (
        "Whether the person chooses to count all of their qualified Medicaid "
        "waiver payments, excluded from gross income, as earned income for "
        "the EITC (EIC worksheet line 2) and, through Form 1040 line 1d, for "
        "the child and dependent care credit, which also counts the payments "
        "when only the additional child tax credit election is made. The "
        "additional child tax credit and the CalEITC follow this choice "
        "unless their own elections are set. Spouses filing jointly can "
        "choose differently. "
        "Defaults to false: a provider whose only earnings are excluded pay "
        "then gets no EITC."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        # Q&A 9: include all, but not part, of the payments for the EIC or ACTC.
        "https://www.irs.gov/individuals/certain-medicaid-waiver-payments-may-be-excludable-from-income",
        "https://www.irs.gov/instructions/i1040gi",
    )
