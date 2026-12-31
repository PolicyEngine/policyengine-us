from policyengine_us.model_api import *


class co_tanf_current_child_support_received(Variable):
    value_type = float
    entity = SPMUnit
    label = "Current child support received for Colorado Works"
    documentation = (
        "Total current child support received by the unit in the month, "
        "excluding payments on arrears. Use zero for a month with no "
        "current payments. A yearly entry is an annual total for application "
        "only. The default of -1 marks an unreported amount."
    )
    unit = USD
    definition_period = MONTH
    default_value = -1
    set_input = None
    reference = "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=12030&fileName=9%20CCR%202503-6#page=50"

    def formula(spm_unit, period, parameters):
        annual = annual_current_support(spm_unit, period.this_year)
        return where(annual < 0, -1, annual / MONTHS_IN_YEAR)


def annual_current_support(spm_unit, year):
    # Splitting on entry would destroy the sentinel and invent monthly reports.
    simulation = spm_unit.simulation
    variable = "co_tanf_current_child_support_received"
    if not has_input_for_period(simulation, variable, year):
        return np.full(spm_unit.count, -1.0)
    return cents(spm_unit(variable, year))


def cents(amount):
    # Restore cent inputs after Core's float32 storage, preserving finer
    # precision when rounding would change the stored value.
    value = np.asarray(amount, dtype=np.float64)
    rounded = np.round(value, 2)
    return where(rounded.astype(np.float32) == value, rounded, value)
