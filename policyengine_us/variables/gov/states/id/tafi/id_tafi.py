from policyengine_us.model_api import *


# Remove float32 subtraction residue before rounding down to whole dollars.
_GRANT_DECIMAL_PLACES = 4


class id_tafi(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho Temporary Assistance for Families in Idaho (TAFI)"
    unit = USD
    definition_period = MONTH
    # IDAPA 16.03.08 §§ 248, 252, 254, PDF pages 20–21.
    reference = (
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=20"
    )
    defined_for = "id_tafi_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi
        grant_standard = spm_unit("id_tafi_grant_standard", period)
        return min_(grant_standard, p.maximum_grant)

    def formula_2022_03_17(spm_unit, period, parameters):
        p = parameters(period).gov.states.id.tafi
        grant_standard = spm_unit("id_tafi_grant_standard", period)
        has_earned_income = spm_unit("id_tafi_countable_earned_income", period) > 0
        rounded_grant = np.floor(np.round(grant_standard, _GRANT_DECIMAL_PLACES))
        grant = min_(
            where(has_earned_income, rounded_grant, grant_standard), p.maximum_grant
        )
        return where(grant >= p.minimum_payment, grant, 0)
