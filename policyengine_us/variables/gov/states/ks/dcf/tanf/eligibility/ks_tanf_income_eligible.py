from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ks.dcf.tanf.ks_tanf_storage_helpers import (
    storage_error,
)


class ks_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Kansas TANF income eligibility"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-30-4-110",
        "https://content.dcf.ks.gov/ees/keesm/current/keesm7110.htm",
    )
    defined_for = StateCode.KS

    def formula(spm_unit, period, parameters):
        # Per K.A.R. 30-4-110 and KEESM 7110:
        # Countable income must be less than the payment standard
        countable_income = spm_unit("ks_tanf_countable_income", period)
        payment_standard = spm_unit("ks_tanf_maximum_benefit", period)
        # Income equal to the standard fails, also when it is stored a little
        # below it.
        shortfall = payment_standard.astype(np.float64) - countable_income
        return shortfall > storage_error(payment_standard)
