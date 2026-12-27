from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import payable_grant


class mn_mfip_takes_snap_instead(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Minnesota family takes SNAP instead of MFIP with food only"
    documentation = (
        "Nobody gets both SNAP and the food part of MFIP for a month. The model "
        "assumes that a family whose income leaves no MFIP cash takes SNAP if it "
        "is more than the food part and the housing assistance grant together."
    )
    definition_period = MONTH
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.26#stat.142G.26.3"
    defined_for = "mn_mfip_housing_assistance_grant_eligible"

    def formula(spm_unit, period, parameters):
        # Emergency allotments bring SNAP alone to the SNAP maximum, or to at most $95
        # more than that. They bring MFIP food to the maximum too, and the housing
        # assistance grant of $110 comes on top.
        emergency = parameters(period).gov.usda.snap.emergency_allotment
        if emergency.allowed and emergency.in_effect.MN:
            return False
        p = parameters(period).gov.states.mn.dcyf.mfip.housing_assistance_grant
        food = min_(
            payable_grant(spm_unit, period, parameters),
            spm_unit("mn_mfip_food_portion", period),
        )
        snap = spm_unit("mn_mfip_snap_without_housing_grant", period)
        return snap > food + p.amount
