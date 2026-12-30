from math import prod

from policyengine_core.periods import period as to_period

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


def own_entries(spm_unit, name, periods, *, with_overrides=False):
    """What each household itself entered for each period, None where it left it out.

    If one household has an entry, Core fills in the default for the others. If one
    enters the year and another a few months, Core can carry the last of these months
    forward. So the entries have to come from the situation, not from the array.

    Returns None if the situation holds no entry for these periods, as with a data
    file or an array that covers every household.
    With overrides, also flag households with overlapping entries of different lengths.
    """
    overrides = []
    simulation = spm_unit.simulation
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )

    def read(record):
        value = (record or {}).get(name)
        if not isinstance(value, dict):
            value = {default: value}
        given = {
            to_period(key): entry
            for key, entry in value.items()
            if key is not None and entry is not None
        }
        # An entry for the month goes before one for the year.
        shortest_first = sorted(given, key=lambda when: when.size_in_months)
        if with_overrides:
            overrides.append(
                any(
                    len({when.size_in_months for when in given if when.contains(p)}) > 1
                    for p in periods
                )
            )
        return [
            next((given[when] for when in shortest_first if when.contains(p)), None)
            for p in periods
        ]

    situation = situation or {}
    rows = [read(record) for record in (situation.get("spm_units") or {}).values()]
    if all(entry is None for row in rows for entry in row):
        return None
    # A chart repeats all households at each point, in the same order. People whom
    # the situation puts in no SPM unit follow in units of their own.
    points = prod(group[0]["count"] for group in situation.get("axes") or () if group)
    unlisted = spm_unit.count // points - len(rows)
    entries = (rows + [[None] * len(periods)] * unlisted) * points
    if with_overrides:
        return entries, np.array((overrides + [False] * unlisted) * points)
    return entries


def energy_assistance_answers(spm_unit, year):
    """Each household's answers for the twelve months: 1, 0, or -1 if missing."""
    name = "has_snap_qualifying_energy_assistance"
    months = year.get_subperiods(MONTH)
    answers = np.column_stack([spm_unit(name, month) for month in months])
    result = own_entries(spm_unit, name, months, with_overrides=True)
    if result is None:
        return answers
    own, overrides = result
    entered = np.array(
        [[-1 if entry is None else entry for entry in row] for row in own],
        dtype=float,
    )
    # An entry for the year can be missing in the array beside a neighbor's months.
    # Core can carry a monthly override through the rest of the year.
    use_entered = overrides[:, None] | (entered == -1) | (answers == -1)
    return where(use_entered, entered, answers)


def energy_assistance_counts(spm_unit, period):
    """Whether the household says that energy assistance counts in this month."""
    answers = energy_assistance_answers(spm_unit, period.this_year)
    return answers[:, period.start.month - 1] == 1


def total_billed(spm_unit, period, bills):
    """The bills added up, where an account with a credit has no bill.

    A credit on one account doesn't pay the bill of another.
    """
    billed = [max_(spm_unit(bill, period), 0) for bill in bills]
    return sum(billed)


def has_complete_utility_inputs(spm_unit, period, p):
    """Whether the entries let the rules on energy assistance, water and sewage and
    actual bills apply.

    p holds the parameters in gov.usda.snap.income.deductions.utility. Only the regions
    in full_year_entries_required ask for complete entries.
    """
    region = spm_unit.household("snap_utility_region_str", period)
    required = is_in(region, p.full_year_entries_required)
    if not required.any():
        return ~required
    return ~required | has_full_year_of_entries(spm_unit, period)


def has_complete_assistance_answers(spm_unit, period, p):
    """Whether the entries let the rule on energy assistance apply.

    Unlike has_complete_utility_inputs, it doesn't ask what a bill for
    electricity or a fuel pays for, because the assistance settles the
    allowance either way.
    """
    region = spm_unit.household("snap_utility_region_str", period)
    required = is_in(region, p.full_year_entries_required)
    if not required.any():
        return ~required
    return ~required | has_full_year_of_answers(spm_unit, period)


def has_full_year_of_answers(spm_unit, period):
    """Whether a home answered on energy assistance for all twelve months.

    A home with a member without eligible immigration status doesn't count.
    """
    year = period.this_year
    answers = energy_assistance_answers(spm_unit, year)
    complete = ((answers == 0) | (answers == 1)).all(axis=1)
    if not complete.any():
        return complete

    person = spm_unit.members
    # How much of a bill counts beside a member without eligible immigration status is
    # open in Kentucky: the state's manual takes out that member's equal share, and the
    # model asks who pays, as the federal rule does
    # (us-ky:snap-ineligible-noncitizen-shelter-costs in source_conflicts). Such a home
    # keeps the previous calculation, because more costs could go further from the manual.
    complete &= ~spm_unit.any(~person("is_snap_immigration_status_eligible", period))
    return complete


def has_full_year_of_entries(spm_unit, period):
    """Use the Kentucky rules only for households with a full calendar year."""
    complete = has_full_year_of_answers(spm_unit, period)
    if not complete.any():
        return complete

    year = period.this_year
    # Any of these bills may pay for heating or air conditioning. Neither a
    # fuel type nor a calculated false answers both questions.
    fuel = (
        total_billed(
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
    for name in ("has_heating_expense", "has_cooling_expense"):
        if not has_input_for_period(spm_unit.simulation, name, year):
            return complete & ~fuel
        own = own_entries(spm_unit, name, [year])
        if own is not None:
            complete &= ~fuel | np.array([entry is not None for (entry,) in own])
    return complete
