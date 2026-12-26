from policyengine_us.model_api import *


class vt_reach_up(Variable):
    value_type = float
    entity = SPMUnit
    label = "Vermont Reach Up (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://legislature.vermont.gov/statutes/fullchapter/33/011",
        # PDF pages 56-57, Rule 2242.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=56",
        # PDF pages 1, 43, 47.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules-Adopted/B20-02.pdf#page=43",
    )
    defined_for = "vt_reach_up_eligible"

    def formula(spm_unit, period, parameters):
        return spm_unit("vt_reach_up_before_minimum", period)

    def formula_2019_06_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.vt.dcf.reach_up
        benefit = spm_unit("vt_reach_up_before_minimum", period)
        # Rule 2242(b) exempts parent share recipients from withholding.
        parent_share = spm_unit("vt_reach_up_receives_parent_share", period)
        return where(parent_share | (benefit >= p.minimum_grant), benefit, 0)
