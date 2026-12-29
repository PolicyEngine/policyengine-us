from policyengine_us.model_api import *


class id_tafi_grant_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho TAFI grant standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/idaho/IDAPA-16.03.08.249",
        "https://www.law.cornell.edu/regulations/idaho/IDAPA-16.03.08.250",
        "https://www.law.cornell.edu/regulations/idaho/IDAPA-16.03.08.252",
    )
    defined_for = StateCode.ID

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractional cents from uprating until the payment is floored.
        self.dtype = np.dtype(np.float64)

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi
        earned = spm_unit("id_tafi_countable_earned_income", period)
        unearned = spm_unit("id_tafi_countable_unearned_income", period)
        table = spm_unit("id_tafi_work_incentive_amount", period)
        # An annual cent of unearned income is $1/1,200 per month.
        # Earnings already retain the precision of the annual sources.
        earned = earned.astype(np.float64)
        unearned = np.rint(unearned.astype(np.float64) * 1_200) / 1_200
        table = np.round(table.astype(np.float64), 2)
        return max_(where(earned > 0, table - earned, p.maximum_grant) - unearned, 0)
