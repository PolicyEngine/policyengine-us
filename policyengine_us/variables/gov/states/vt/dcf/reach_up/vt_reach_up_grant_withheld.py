from policyengine_us.model_api import *


class vt_reach_up_grant_withheld(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Vermont Reach Up grant withheld below the payment minimum"
    definition_period = MONTH
    defined_for = "vt_reach_up_eligible"
    reference = (
        # PDF pages 56-57, Rule 2242(b)(1).
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=56",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules-Adopted/B19-04.pdf#page=137",
    )

    def formula_2019_06_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.vt.dcf.reach_up
        takes_up = spm_unit("takes_up_tanf_if_eligible", period.this_year)
        parent_share = spm_unit("vt_reach_up_receives_parent_share", period)
        grant = spm_unit("vt_reach_up_before_minimum", period)
        # Rule 2242(b)(1)(i) includes grants rounded to zero even with a parent share.
        return takes_up & ((grant == 0) | ((grant < p.minimum_grant) & ~parent_share))
