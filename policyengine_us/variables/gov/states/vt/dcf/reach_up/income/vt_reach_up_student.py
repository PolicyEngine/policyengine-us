from policyengine_us.model_api import *
from policyengine_core.periods import period as to_period
from policyengine_us.tools.general import has_input_for_period


def entered(entity, name, period):
    """Distinguish omitted rows from explicit false in Core's input array."""
    sim = entity.simulation
    if not has_input_for_period(sim, name, period):
        return np.zeros(entity.count, dtype=bool)
    situation = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_builder_input", None
    )
    records = (situation or {}).get(entity.entity.plural, {})
    if not records:
        # A flat array supplies every row.
        return np.ones(entity.count, dtype=bool)
    default = (
        getattr(sim, "_ltss_builder_default_period", None) or sim.default_input_period
    )

    def supplied(record):
        value = (record or {}).get(name)
        if not isinstance(value, dict):
            value = {default: value}
        return any(
            entry is not None
            and key is not None
            and (to_period(key).contains(period) or period.contains(to_period(key)))
            for key, entry in value.items()
        )

    mask = [supplied(record) for record in records.values()]
    if not any(mask):
        # A later set_input supplied a full array outside the situation.
        return np.ones(entity.count, dtype=bool)
    # Axes repeat the input rows. Core appends unlisted units after those supplied.
    points = 1
    for group in situation.get("axes") or []:
        if group:
            points *= group[0]["count"]
    missing = entity.count // points - len(mask)
    return np.tile(mask + [False] * missing, points)


def resolved(person, period, name, fallback):
    """Apply the usual formula to missing rows when an input bypasses it."""
    value = person(name, period)
    if not has_input_for_period(person.simulation, name, period):
        return value
    mask = entered(person, name, period)
    if np.all(mask):
        return value
    return where(mask, value, fallback(person, period))


class vt_reach_up_student(Variable):
    value_type = bool
    entity = Person
    label = "Vermont Reach Up student for the earnings exclusion"
    documentation = (
        "Full- or part-time enrollment, including breaks with planned return. "
        "Enter false for withdrawal. An explicit monthly full-time secondary "
        "entry of true takes precedence for eligibility and earnings."
    )
    definition_period = MONTH
    defined_for = StateCode.VT
    reference = "https://outside.vermont.gov/dept/DCF/Shared%20Documents/ESD/Rules/2200-Reach-Up.pdf#page=78"

    def formula(person, period, parameters):
        return annual_enrollment(person, period)


def _assumed_k12(person, year):
    # Match is_in_k12_school's age imputation for missing rows in a mixed array.
    age = person("age", year)
    return (age >= 5) & (age <= 17)


def annual_enrollment(person, period):
    year = period.this_year
    # An explicit part-time pupil qualifies. An age-based K-12 guess
    # cannot override a reported end to full-time attendance.
    k12 = resolved(person, year, "is_in_k12_school", _assumed_k12)
    full_time = where(
        entered(person, "is_full_time_student", year),
        person("is_full_time_student", year),
        k12 | person("is_full_time_college_student", year),
    )
    return (
        full_time
        | (entered(person, "is_in_k12_school", year) & k12)
        | person("is_in_secondary_school", year)
        | person("four_year_college_student", year)
        | person("is_part_time_college_student", year)
        | person("technical_institution_student", year)
    )
