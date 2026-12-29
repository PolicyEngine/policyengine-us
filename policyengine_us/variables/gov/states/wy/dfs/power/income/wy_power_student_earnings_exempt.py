from policyengine_us.model_api import *


def _entered(person, name, year):
    """Whether each person has an own entry of this input for the year."""
    simulation = person.simulation
    if not has_input_for_period(simulation, name, year):
        return person.filled_array(False)
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    entered = []
    for row in ((situation or {}).get("people") or {}).values():
        entry = row.get(name)
        if isinstance(entry, dict):
            entry = entry.get(str(year), entry.get(year.start.year))
        entered.append(entry is not None)
    if not any(entered) or person.count % len(entered):
        # An array supplies everybody's entry.
        return person.filled_array(True)
    return np.tile(entered, person.count // len(entered))


def _full_time_pupil(person, period):
    """Whether the entries or the defaults make each person a full-time pupil."""
    year = period.this_year
    # The person's own entry decides, the one on full-time status first.
    # Another person's entry turns the yearly default off for everybody.
    full_time = person("is_full_time_student", year)
    in_school = person("is_in_k12_school", year) | person(
        "is_full_time_college_student", year
    )
    # The default for the year stops at a yearly age of 18. Take the months
    # before the birthday in, from the same starting age.
    return where(
        _entered(person, "is_full_time_student", year),
        full_time,
        where(
            _entered(person, "is_in_k12_school", year),
            in_school,
            full_time | (person("age_in_month", period) >= 5),
        ),
    )


class wy_power_student_earnings_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Wyoming POWER student earnings are exempt"
    definition_period = MONTH
    reference = "https://wyoleg.gov/statutes/compress/title42.pdf#page=25"
    documentation = (
        "W.S. 42-2-202(d)(iii) excludes a dependent full-time student's "
        "earnings before age 18, except for minor parents. Ages 5 through 17 "
        "in the month default to full-time attendance unless is_full_time_student "
        "or is_in_k12_school is entered for the person. Enter false for each "
        "school leaver. "
        "Every adult in the SPM unit, on SSI or not, is presumed to be a caretaker. "
        "Set wy_power_student_earnings_exempt to false if none provides care."
    )
    defined_for = StateCode.WY

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age_in_month", period)
        lives_with_adult = person.spm_unit.any(age >= 18)
        return (
            (age < 18)
            & _full_time_pupil(person, period)
            & ~person("is_parent", year)
            & ~person("wy_power_emancipated", period)
            & lives_with_adult
        )
