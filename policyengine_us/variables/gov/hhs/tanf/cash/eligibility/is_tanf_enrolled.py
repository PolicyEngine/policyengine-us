from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class is_tanf_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Enrolled in TANF"
    documentation = (
        "Whether the family is currently enrolled in the Temporary "
        "Assistance for Needy Families program. Defaults to reported TANF "
        "receipt (receives_tanf); set directly to override."
    )

    def formula(spm_unit, period, parameters):
        name = "receives_tanf"
        enrolled = spm_unit(name, period)
        if spm_unit.count == 1:
            return enrolled
        # A month entered by another family can replace a carried answer
        # with the default. An explicit false ends only that family's spell.
        simulation = spm_unit.simulation
        months = simulation.get_holder(name).get_input_periods(simulation.branch_name)
        missing = np.ones(spm_unit.count, dtype=bool)
        for month in sorted(months, key=lambda m: m.start, reverse=True):
            if month.start > period.start:
                continue
            answered = reported(spm_unit, name, month)
            enrolled = where(missing & answered, spm_unit(name, month), enrolled)
            missing &= ~answered
            if not missing.any():
                break
        return enrolled
