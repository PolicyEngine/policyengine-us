from policyengine_us.model_api import *


class id_tafi(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho Temporary Assistance for Families in Idaho (TAFI)"
    unit = USD
    definition_period = MONTH
    # IDAPA 16.03.08 §§ 248, 252 (7-1-98), 254 (7-1-98).
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=20",
        "https://adminrules.idaho.gov/rules/2019%20Archive%20C1/16/160308.pdf#page=22",
    )
    defined_for = "id_tafi_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi
        grant = spm_unit("id_tafi_grant_standard", period).astype(np.float64)
        # Direct grant entries keep their four-decimal payment precision.
        # For calculated grants remove only floating-point subtraction noise
        # so an uprated amount just below a dollar stays below it.
        entered = has_input_for_period(
            spm_unit.simulation, "id_tafi_grant_standard", period
        )
        grant = np.round(grant, 4 if entered else 11)
        has_earned = spm_unit("id_tafi_countable_earned_income", period) > 0
        grant = min_(where(has_earned, np.floor(grant), grant), p.maximum_grant)
        return where(grant >= p.minimum_payment, grant, 0)
