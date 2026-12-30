from policyengine_us.model_api import *


class is_snap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "SNAP eligible"
    documentation = "Whether this SPM unit is eligible for SNAP benefits"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/7/2028",
        "https://www.law.cornell.edu/uscode/text/7/2017#a",
        "https://www.law.cornell.edu/uscode/text/7/2014#c",
        "https://www.law.cornell.edu/uscode/text/7/2015#f",
    )

    def formula(spm_unit, period, parameters):
        # Income, asset, categorical and member rules.
        meets_other_rules = spm_unit(
            "is_snap_eligible_before_allotment_requirement", period
        )
        ca_allotment_requirement = spm_unit(
            "ca_snap_meets_allotment_requirement", period
        )
        tx_allotment_requirement = spm_unit(
            "tx_snap_meets_allotment_requirement", period
        )
        state_allotment_requirement = spm_unit(
            "snap_meets_state_allotment_requirement", period
        )
        return (
            meets_other_rules
            & ca_allotment_requirement
            & tx_allotment_requirement
            & state_allotment_requirement
        )
