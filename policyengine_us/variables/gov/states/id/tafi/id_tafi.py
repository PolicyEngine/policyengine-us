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
        grant_standard = spm_unit("id_tafi_grant_standard", period).astype(np.float64)
        has_earned_income = spm_unit("id_tafi_countable_earned_income", period) > 0
        rounded_grant = np.floor(grant_standard)
        grant = min_(
            where(has_earned_income, rounded_grant, grant_standard),
            float(p.maximum_grant),
        )
        return where(grant >= float(p.minimum_payment), grant, 0.0)
