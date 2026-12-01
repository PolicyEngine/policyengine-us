from policyengine_us.model_api import *
from policyengine_us.tools.childcare_inputs import childcare_input_mask


class co_ccap_is_in_entry_process(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Whether applicants are in the entry process of the Colorado Child Care Assistance Program"
    definition_period = MONTH
    # defined_for = StateCode.CO
    default_value = True


def co_ccap_review_flags(spm_unit, period, has_authorization):
    entry = "co_ccap_is_in_entry_process"
    redetermination = "co_ccap_is_in_re_determination_process"
    # A default or carried review flag does not interrupt an authorization.
    return tuple(
        spm_unit(name, period)
        & (~has_authorization | childcare_input_mask(spm_unit, name, period))
        for name in (entry, redetermination)
    )
