from policyengine_us.model_api import *


def income_after_disregard(person, period, parameters, gross_earned):
    """What is left of each person's `gross_earned` after the $120 and the disregard."""
    p = parameters(period).gov.states.tx.tanf.income

    is_continuing_recipient = person.spm_unit("tx_tanf_is_continuing_recipient", period)

    # Step 1: Subtract work expense deduction ($120, not to exceed earnings)
    work_expense = min_(p.deductions.work_expense, gross_earned)
    after_work_expense = max_(gross_earned - work_expense, 0)

    # For applicants (not enrolled): the model takes 33%. Handbook A-1425.2 has 1/3.
    applicant_disregard = after_work_expense * p.disregards.applicant_fraction

    # A-1425.3 limits paid uses by worker, independently of the
    # household's Part B status under A-1341.
    recipient_disregard = min_(
        after_work_expense * p.disregards.continuing_recipient_rate,
        p.disregards.continuing_recipient_cap,
    )
    if period.start.date >= date(2026, 10, 1):
        used = person("tx_tanf_disregard_months_used", period)
        unavailable = person("tx_tanf_disregard_unavailable", period)
        exhausted = used >= p.disregards.continuing_recipient_months
        recipient_disregard = where(unavailable | exhausted, 0, recipient_disregard)

    disregard = where(
        is_continuing_recipient,
        recipient_disregard,
        applicant_disregard,
    )

    return max_(after_work_expense - disregard, 0)


class tx_tanf_earned_income_after_disregard_person(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF earned income after disregards (person)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1420-types-deductions",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-409",
    )
    defined_for = StateCode.TX

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractions of a cent through the income limit and the grant.
        self.dtype = np.float64

    def formula(person, period, parameters):
        gross_earned = person("tx_tanf_gross_earned_income", period)
        return income_after_disregard(person, period, parameters, gross_earned)
