from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_is_monthly_assistance_unit_member import (
    income_counts,
)
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_storage_helpers import (
    ANNUAL_CENTS_PER_MONTHLY_DOLLAR,
    annual_cents,
    countable_cents,
)


def ks_tanf_grant_before_minimum(spm_unit, period, parameters):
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
    countable = countable_cents(spm_unit, period, parameters)
    person = spm_unit.members
    support = spm_unit.sum(
        annual_cents(person, "child_support_received", period)
        * income_counts(person, period)
    )
    # KEESM 7402 and K.A.R. 30-4-140(a): round down only the final payment.
    deficit = maximum_benefit.astype(np.float64) * ANNUAL_CENTS_PER_MONTHLY_DOLLAR - (
        countable - support
    )
    return np.floor(max_(deficit, 0) / ANNUAL_CENTS_PER_MONTHLY_DOLLAR)


class ks_tanf_application_date(Variable):
    value_type = date
    entity = SPMUnit
    definition_period = MONTH
    label = "Kansas TANF application date in the first month of assistance"
    defined_for = StateCode.KS
    reference = "https://content.dcf.ks.gov/ees/keesm/soc_rev_84_08-17.html"


def minimum_for_month(spm_unit, period, parameters):
    minimum = parameters(period).gov.states.ks.dcf.tanf.minimum_payment
    # Revision 84 ended the first-month exception on August 18, 2017.
    applied = spm_unit("ks_tanf_application_date", period)
    first_month = applied.astype("datetime64[M]") == np.datetime64(
        period.start.date, "M"
    )
    return where(first_month & (applied < np.datetime64("2017-08-18")), 0, minimum)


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
        payment = ks_tanf_grant_before_minimum(spm_unit, period, parameters)
        # K.A.R. 30-4-140(a) and KEESM 1512.5: no payment is issued below the
        # minimum, and the unit stays a recipient (ks_tanf_payment_withheld).
        # We don't prorate the application month at the moment (KEESM 7401).
        minimum_payment = minimum_for_month(spm_unit, period, parameters)
        return where(payment >= minimum_payment, payment, 0)
