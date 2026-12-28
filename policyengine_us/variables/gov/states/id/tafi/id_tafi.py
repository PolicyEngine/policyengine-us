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
        # Remove storage noise at $0.0001 precision before flooring.
        # Grants from annual cents are at least $1/6,000 apart.
        grant = np.round(
            spm_unit("id_tafi_grant_standard", period).astype(np.float64), 4
        )
        has_earned = spm_unit("id_tafi_countable_earned_income", period) > 0
        grant = min_(where(has_earned, np.floor(grant), grant), p.maximum_grant)
        return where(grant >= p.minimum_payment, grant, 0)
