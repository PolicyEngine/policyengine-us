from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_is_monthly_assistance_unit_member import (
    income_counts,
)
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_storage_helpers import (
    storage_error,
)


def ks_tanf_grant_before_minimum(spm_unit, period):
    """Return the whole-dollar monthly grant before the minimum payment."""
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
    is_member = income_counts(person, period)
    assigned_child_support = spm_unit.sum(
        person("child_support_received", period) * is_member
    )
    benefit_countable_income = (
        countable_income.astype(np.float64) - assigned_child_support
    )
    benefit = max_(
        maximum_benefit.astype(np.float64) - benefit_countable_income,
        0,
    )
    # KEESM 7402 and K.A.R. 30-4-140(a): "All money payments shall be
    # rounded down to the next lowest dollar." Only the error of a stored
    # amount counts as the next dollar, so a $9.999667 deficit is $9.
    return np.floor(benefit + storage_error(maximum_benefit))


class ks_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kansas Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 29 and 40. K.A.R. 30-4-100 and 30-4-140(a)
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=29",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm7400.htm#7402",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm1512.htm#1512.5",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm6220.htm",
    )
    defined_for = "ks_tanf_eligible"

    def formula(spm_unit, period, parameters):
        payment = ks_tanf_grant_before_minimum(spm_unit, period)
        # K.A.R. 30-4-140(a) and KEESM 1512.5: no payment is issued below the
        # minimum, and the unit stays a recipient (ks_tanf_payment_withheld).
        # We don't prorate the application month at the moment (KEESM 7401).
        minimum_payment = parameters(period).gov.states.ks.dcf.tanf.minimum_payment
        return where(payment >= minimum_payment, payment, 0)
