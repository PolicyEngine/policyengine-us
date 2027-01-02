from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md.tca.income.md_tca_countable_earned_income import (
    countable_earnings,
)
from policyengine_us.variables.gov.states.md.tca.income.md_tca_countable_income import (
    income_before_unit_support,
)


class md_tca_payment_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA countable income for payment"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0902%20TCA%20Earned%20Income%20rev%2011.22.doc",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.13.aspx",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("md_tca_countable_income", period)

    def formula_2022_11(spm_unit, period, parameters):
        rate = parameters(period).gov.states.md.tca.income.deductions.earned.recipient
        earnings = countable_earnings(spm_unit, period, parameters, rate)
        unearned = spm_unit("md_tca_countable_unearned_income", period)
        tested = spm_unit("md_tca_countable_earned_income", period)
        return adjusted_total(spm_unit, period, earnings - tested, earnings + unearned)

    def formula_2022_12_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.md.tca.income.deductions.earned
        rate = spm_unit.filled_array(p.recipient)
        earnings = countable_earnings(spm_unit, period, parameters, rate)
        # Compare before unit support so its zero floor cannot hide the
        # wage adjustment when the entered total includes other income.
        test_rate = where(
            spm_unit("is_tanf_enrolled", period), p.recipient, p.applicant
        )
        tested, _ = income_before_unit_support(
            spm_unit,
            period,
            parameters,
            spm_unit("md_tca_countable_earned_income", period),
            test_rate,
        )
        payment, unit_support = income_before_unit_support(
            spm_unit, period, parameters, earnings, rate
        )
        net_payment = payment - min_(unit_support, max_(payment, 0))
        return adjusted_total(spm_unit, period, payment - tested, net_payment)


def adjusted_total(spm_unit, period, change, payment):
    total = spm_unit("md_tca_countable_income", period)
    # Preserve unitemized income. A zero beside earnings may be input padding.
    adjusted = where(
        spm_unit("is_tanf_enrolled", period), total, max_(total + change, 0)
    )
    adjusted = where(total == 0, payment, adjusted)
    gross = spm_unit.members("md_tca_gross_earned_income", period)
    return where(spm_unit.any(gross != 0), adjusted, total)
