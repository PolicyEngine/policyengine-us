from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.az.hhs.ccap.eligibility.az_ccap_eligible import (
    assisted_children,
)


class az_ccap_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Arizona Child Care Assistance Program copay"
    definition_period = MONTH
    defined_for = StateCode.AZ
    reference = (
        "https://des.az.gov/sites/default/files/dl/CCA-0229AFY26.pdf#page=1",
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=33",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.az.hhs.ccap.copay
        person = spm_unit.members
        fee_level = spm_unit("az_ccap_fee_level", period)
        # R6-5-4915(B)-(C): in a foster family charge only for children
        # assisted on the parent's separate application.
        foster = person("is_in_foster_care", period)
        chargeable_child = where(
            spm_unit.project(spm_unit.any(foster)),
            assisted_children(spm_unit, period) & ~foster,
            person("az_ccap_eligible_child", period),
        )
        attending_days = person("childcare_attending_days_per_month", period.this_year)
        # We don't model the Transitional Child Care (TCC) rule that waives the
        # copay beyond the third child at the moment, since TCC enrollment is not
        # separately tracked.
        # `fee_level` is SPMUnit-level, so project it to persons before multiplying
        # by the person-level attendance/eligibility arrays (avoids a NumPy
        # broadcasting error when SPM units and persons differ in count).
        per_child_copay = (
            spm_unit.project(p.daily[fee_level]) * attending_days * chargeable_child
        )
        return where(
            spm_unit("az_ccap_copay_exempt", period),
            0,
            spm_unit.sum(per_child_copay),
        )
