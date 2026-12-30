from policyengine_us.model_api import *


class dc_power(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC Program on Work, Employment, and Responsibility (POWER)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.52",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.51",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72#(a)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-208.04",
    )
    defined_for = "dc_power_eligible"

    def formula(spm_unit, period, parameters):
        standard_payment = spm_unit("dc_tanf_standard_payment", period)
        countable_income = spm_unit("dc_tanf_countable_income", period)
        grant = max_(standard_payment - countable_income, 0)
        # The family stays eligible, but a grant below the minimum isn't paid
        # (§ 4-205.51). Two thirds of a recipient's earnings can be left out, so a
        # third of a cent is real. Compare in tenths of a cent, so that float32
        # noise can't cost a family a grant of exactly $10.
        exact = standard_payment.astype(np.float64) - countable_income.astype(
            np.float64
        )
        minimum = parameters(period).gov.states.dc.dhs.power.minimum_payment
        return where(np.round(exact, 3) >= minimum, grant, 0)
