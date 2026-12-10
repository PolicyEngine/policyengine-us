from policyengine_us.model_api import *


class ks_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kansas Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 29, 40
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=29",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm1512.htm#1512.5",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm6220.htm",
    )
    defined_for = "ks_tanf_eligible"

    def formula(spm_unit, period, parameters):
        # Per K.A.R. 30-4-100 and KEESM 6220 (Assigned Support Retained by
        # CSS, TANF only):
        # Benefit = payment standard - countable income. Assigned child support
        # is retained by the state, so it is counted only for the income
        # eligibility test and excluded from the payment amount:
        # "If eligible, the support shall be excluded in determining the amount
        # of payment."
        # We treat all received child support as assigned to the state at the
        # moment; we don't track CSS retention status.
        maximum_benefit = spm_unit("ks_tanf_maximum_benefit", period)
        countable_income = spm_unit("ks_tanf_countable_income", period)
        # Subtract only assistance-unit members' child support, matching the
        # SSI exclusion applied to countable income (KEESM 4113).
        person = spm_unit.members
        is_member = person("ks_tanf_is_assistance_unit_member", period.this_year)
        assigned_child_support = spm_unit.sum(
            person("child_support_received", period) * is_member
        )
        benefit_countable_income = countable_income - assigned_child_support
        benefit = max_(maximum_benefit - benefit_countable_income, 0)
        minimum_payment = parameters(period).gov.states.ks.dcf.tanf.minimum_payment
        return where(benefit >= minimum_payment, benefit, 0)
