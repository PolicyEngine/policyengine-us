from policyengine_core.periods import period as to_period

from policyengine_us.model_api import MONTH, np


def has_entry(person, name, period, plural="people"):
    """Identify individual inputs before Core fills omitted rows with zero.

    For a variable of another entity, pass its population and plural name.
    """
    simulation = person.simulation
    inputs = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    if period not in inputs and period.this_year not in inputs:
        return person.filled_array(False)

    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    # Core reads "year:2025", "2025-7" and "month:2025-07" as these periods too.
    dates = [period, period.this_year]
    if period.unit == MONTH:
        # It stores an entry for the first day of a month as that month's.
        dates.append(period.first_day)
    entries = []
    for row in situation.get(plural, {}).values():
        value = row.get(name)
        if isinstance(value, dict):
            entered = any(
                item is not None and to_period(key) in dates
                for key, item in value.items()
            )
        else:
            entered = value is not None
        entries.append(entered)

    # Direct array inputs have no matching individual entries.
    if not any(entries) or person.count % len(entries):
        return person.filled_array(True)
    # Axes repeat the original people in order.
    return np.tile(entries, person.count // len(entries))


# is_in_k12_school takes people of these ages as pupils without an entry.
FIRST_PUPIL_AGE, LAST_PUPIL_AGE = 5, 17


def in_k12_school(person, period):
    """is_in_k12_school, with its default for people without an own entry."""
    age = person("age", period.this_year)
    default = (age >= FIRST_PUPIL_AGE) & (age <= LAST_PUPIL_AGE)
    own = has_entry(person, "is_in_k12_school", period)
    return person("is_in_k12_school", period.this_year) | (~own & default)


def full_time_student(person, period):
    """is_full_time_student, with its default for people without an own entry."""
    year = period.this_year
    default = person("is_full_time_college_student", year) | in_k12_school(
        person, period
    )
    own = has_entry(person, "is_full_time_student", period)
    return person("is_full_time_student", year) | (~own & default)


def is_enrolled(spm_unit, period):
    """is_tanf_enrolled, or reported receipt for units without an own entry."""
    own = has_entry(spm_unit, "is_tanf_enrolled", period, "spm_units")
    return spm_unit("is_tanf_enrolled", period) | (
        ~own & spm_unit("receives_tanf", period)
    )
