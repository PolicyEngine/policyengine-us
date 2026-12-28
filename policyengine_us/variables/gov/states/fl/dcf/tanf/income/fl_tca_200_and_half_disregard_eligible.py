from policyengine_us.model_api import *


class fl_tca_200_and_half_disregard_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = (
        "Any member eligible for the Florida TCA $200 and 1/2 earned income disregard"
    )
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.085.html",
        "https://www.flrules.org/gateway/ruleNo.asp?id=65A-4.209",
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=27",
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=28",
    )
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        eligible = spm_unit.members(
            "fl_tca_200_and_half_disregard_eligible_person", period
        )
        return spm_unit.any(eligible)
