from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import mfip_grant


class mn_mfip(Variable):
    value_type = float
    entity = SPMUnit
    label = "Minnesota MFIP"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.2",
        "https://www.revisor.mn.gov/statutes/cite/142G.31#stat.142G.31.6",
    )
    defined_for = "mn_mfip_eligible"

    def formula(spm_unit, period, parameters):
        # The cash part of the grant. The food part, mn_mfip_food_assistance,
        # is paid first and counts under SNAP.
        food = spm_unit("mn_mfip_food_portion", period)
        cash = mfip_grant(spm_unit, period, parameters) - food
        # Part of a federal rent subsidy counts "to the cash portion" alone.
        cash = cash - spm_unit("mn_mfip_countable_rent_subsidy", period)
        # Where income uses up the cash part exactly, 32-bit amounts can leave a
        # tiny remainder. Less than a cent a month isn't a payment.
        return where(np.round(cash.astype(np.float64), 3) >= 0.01, cash, 0)
