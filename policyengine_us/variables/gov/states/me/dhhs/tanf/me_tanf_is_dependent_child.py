from policyengine_us.model_api import *


def _is_for_year(given, year):
    return str(given) == str(year)


def _starts_year(given, year):
    # Core stores an answer for a month or a day as the year that starts there.
    return given.unit != YEAR and given.start == year.start


def _gave_input(record, name, year, default_period, counts):
    """Whether one person's record gives the input for a period that counts."""
    value = record.get(name) if isinstance(record, dict) else None
    entries = value if isinstance(value, dict) else {default_period: value}
    return any(
        entry is not None and counts(to_period(str(key)), year)
        for key, entry in entries.items()
    )


def _entered(person, name, year):
    """Which people's own records give a yearly input.

    Once one person gives it, Core stores false for everyone who doesn't
    (https://github.com/PolicyEngine/policyengine-core/issues/810), so only the
    household's original records tell the two apart. Without them, as in a
    dataset, this counts nobody.
    """
    simulation = person.simulation
    nobody = person.filled_array(False)
    if not has_input_for_period(simulation, name, year):
        return nobody
    # A situation can give a single "person". The builder's copy has "people".
    for source in ("situation_input", "_ltss_builder_input"):
        situation = getattr(simulation, source, None) or {}
        records = situation.get("people")
        if records:
            break
    if not records or person.count % len(records):
        return nobody
    default_period = (
        getattr(simulation, "_ltss_builder_default_period", None)
        or simulation.default_input_period
    )
    # The stored values come from the answers for the calendar year if anyone
    # gives one, and otherwise from those dated to January. Core stores a later
    # month elsewhere, so an answer dated to one counts as blank.
    for counts in (_is_for_year, _starts_year):
        entered = np.array(
            [
                _gave_input(record, name, year, default_period, counts)
                for record in records.values()
            ]
        )
        # An axis enters the input for one person in each copy of the household.
        for axis_group in situation.get("axes") or ():
            for axis in axis_group:
                axis_period = axis.get("period") or default_period
                if axis.get("name") == name and counts(
                    to_period(str(axis_period)), year
                ):
                    entered[axis.get("index") or 0] = True
        if entered.any():
            break
    return np.tile(entered, person.count // len(records))


class me_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Maine TANF dependent child"
    definition_period = MONTH
    # 10-144 C.M.R. Ch. 331, Ch. II, Section A(2)
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2025-07/TANF%20124A%20Rule%20Pages%20%28Clean%29_0.pdf#page=2"
    defined_for = StateCode.ME

    def formula(person, period, parameters):
        limit = parameters(period).gov.states.me.dhhs.tanf.dependent_child_age_limit
        year = period.this_year
        age = person("age", year)
        # A student must attend full time from age 18. Once anyone's record
        # says whether they do, the stored answer is false for everyone who
        # left it blank, so work out their default as is_full_time_student does.
        entered = _entered(person, "is_full_time_student", year)
        default = entered.any() & (
            person("is_full_time_college_student", year)
            | person("is_in_k12_school", year)
        )
        # The default is false from age 18. The federal age test in
        # is_person_demographic_tanf_eligible counts anyone aged 18 in
        # secondary school as a child without it, so this does too.
        assumed = default | (np.floor(age) <= limit.non_student)
        full_time = person("is_full_time_student", year) | (~entered & assumed)
        student = person("is_in_secondary_school", year) & full_time
        return age < where(student, limit.student, limit.non_student)
