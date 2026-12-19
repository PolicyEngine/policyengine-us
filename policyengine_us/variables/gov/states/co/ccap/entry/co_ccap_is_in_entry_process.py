from policyengine_us.model_api import *


class co_ccap_is_in_entry_process(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Whether applicants are in the entry process of the Colorado Child Care Assistance Program"
    documentation = (
        "For each month in a situation with several families, set this flag "
        "for every family or omit it for all families. When all omit it, "
        "a family enters unless it has an active care authorization. If any "
        "family supplies it, Core defaults missing entries to true."
    )
    definition_period = MONTH
    # defined_for = StateCode.CO
    default_value = True

    def formula(spm_unit, period, parameters):
        # An active authorization selects continuation unless a review is reported.
        return ~spm_unit.any(
            spm_unit.members("co_ccap_child_has_authorized_care", period)
        )
