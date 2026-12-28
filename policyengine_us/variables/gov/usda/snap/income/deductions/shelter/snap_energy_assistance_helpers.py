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


def has_complete_utility_inputs(spm_unit, period):
    """Use the Kentucky rules only for households with a full calendar year."""
    year = period.this_year
    complete = np.ones(spm_unit.count, dtype=bool)
    for month in year.get_subperiods(MONTH):
        entry = spm_unit("has_snap_qualifying_energy_assistance", month)
        complete &= (entry == 0) | (entry == 1)
        if not complete.any():
            return complete

    person = spm_unit.members
    # How much of a bill counts beside a member without eligible immigration status is
    # open in Kentucky: the state's manual takes out that member's equal share, and the
    # model asks who pays, as the federal rule does
    # (us-ky:snap-ineligible-noncitizen-shelter-costs in source_conflicts). Such a home
    # keeps the previous calculation, because more costs could go further from the manual.
    complete &= ~spm_unit.any(~person("is_snap_immigration_status_eligible", period))
    if not complete.any():
        return complete

    # Any of these bills may pay for heating or air conditioning. Neither a
    # fuel type nor a calculated false answers both questions.
    fuel = (
        add(
            spm_unit,
            period,
            [
                "pre_subsidy_electricity_expense",
                "gas_expense",
                "bottled_gas_expense",
                "fuel_oil_expense",
                "wood_expense",
                "coal_expense",
                "other_heating_fuel_expense",
            ],
        )
        > 0
    )
    if not (fuel & complete).any():
        return complete
    simulation = spm_unit.simulation
    units = (getattr(simulation, "situation_input", None) or {}).get("spm_units")
    for name in ("has_heating_expense", "has_cooling_expense"):
        if not has_input_for_period(simulation, name, year):
            return complete & ~fuel
        # A supplied array covers every row. In an entity situation Core
        # fills omitted flags with false, so check the original unit as well.
        if units:
            entered = []
            for unit_id in spm_unit.ids:
                value = units.get(unit_id, {}).get(name)
                if isinstance(value, dict):
                    value = value.get(str(year), value.get(year.start.year))
                entered.append(value is not None)
            complete &= ~fuel | np.asarray(entered)
    return complete
