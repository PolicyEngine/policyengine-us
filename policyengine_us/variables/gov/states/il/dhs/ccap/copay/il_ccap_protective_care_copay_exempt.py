from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.ccap.eligibility.il_ccap_protective_care_category import (
    in_approved_protective_care_group,
)


class il_ccap_protective_care_copay_exempt(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Illinois CCAP protective child care copay exempt"
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=54862"

    def formula(spm_unit, period, parameters):
        is_homeless = spm_unit("il_ccap_homeless", period)
        approved_group = in_approved_protective_care_group(spm_unit, period, parameters)
        receives_protective_services = (
            add(
                spm_unit,
                period.this_year,
                ["receives_or_needs_protective_services"],
            )
            > 0
        )
        override = spm_unit("il_ccap_protective_care_override", period)
        return is_homeless | approved_group | receives_protective_services | override
