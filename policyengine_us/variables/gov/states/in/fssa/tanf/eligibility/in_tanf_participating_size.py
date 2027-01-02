from policyengine_us.model_api import *


class in_tanf_participating_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    label = "Number of participating Indiana TANF members"
    defined_for = StateCode.IN
    # FSSA 3450.35.05
    reference = (
        "https://www.in.gov/fssa/dfr/files/3400.pdf#page=41",
        "https://www.in.gov/fssa/dfr/files/2400.pdf#page=29",
    )

    def formula(spm_unit, period, parameters):
        # Keep the full size before the federal TANF age limits are available.
        return spm_unit("spm_unit_size", period.this_year)

    def formula_2010_07(spm_unit, period, parameters):
        # Preserve a supplied size even when only some members have records.
        size = spm_unit("spm_unit_size", period.this_year)
        outside = ~spm_unit.members("in_tanf_is_participating_member", period)
        return where(
            spm_unit("in_tanf_caretaker_only", period),
            1,
            max_(size - spm_unit.sum(outside), 0),
        )
