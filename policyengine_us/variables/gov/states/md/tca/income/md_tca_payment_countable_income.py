from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md.tca.income.md_tca_countable_earned_income import (
    countable_earnings,
)


class md_tca_payment_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA countable income for payment"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0902%20TCA%20Earned%20Income%20rev%2011.22.doc"

    def formula(spm_unit, period, parameters):
        return spm_unit("md_tca_countable_income", period)

    def formula_2022_11(spm_unit, period, parameters):
        rate = parameters(period).gov.states.md.tca.income.deductions.earned.recipient
        earnings = countable_earnings(spm_unit, period, parameters, rate)
        unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        # The applicant and recipient disregards differ only for counted
        # earnings. Without any, the income of the eligibility test sets the
        # payment, so an entered countable amount counts here too.
        gross = spm_unit.members("md_tca_gross_earned_income", period)
        return where(
            spm_unit.any(gross != 0),
            earnings + unearned,
            spm_unit("md_tca_countable_income", period),
        )
