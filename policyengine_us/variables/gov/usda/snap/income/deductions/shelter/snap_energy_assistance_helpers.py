from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def energy_assistance_could_count(spm_unit, period, p):
    """Whether energy assistance would give the household the standard allowance.

    p holds the parameters in gov.usda.snap.income.deductions.utility.
    """
    state = spm_unit.household("state_code", period)
    could_count = p.standard_with_energy_assistance[state].astype(bool)
    # Since P.L. 119-21, this needs an elderly or disabled member. A household that was
    # certified before keeps the allowance without one until its next recertification.
    if p.heat_and_eat_requires_elderly_disabled:
        state_code = spm_unit.household("state_code_str", period)
        could_count = could_count & (
            spm_unit("has_snap_elderly_disabled_member", period)
            | is_in(state_code, p.heat_and_eat_until_recertification)
        )
    return could_count


def energy_assistance_is_open(spm_unit, period, p):
    """Whether assistance could count, but no entry says if it does in this month.

    With assistance, the household is due the standard allowance, whatever its bills.
    So while this is open, water and sewage still count as two utilities, and actual
    bills count only up to that allowance.
    """
    is_entered = has_input_for_period(
        spm_unit.simulation, "has_snap_qualifying_energy_assistance", period
    )
    return energy_assistance_could_count(spm_unit, period, p) & (not is_entered)
