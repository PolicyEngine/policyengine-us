from policyengine_us.model_api import *


def reported_student_status(person, period):
    """Identify the people who answered, including an explicit false."""
    simulation = person.simulation
    name = "is_full_time_student"
    if not has_input_for_period(simulation, name, period):
        return np.zeros(person.count, dtype=bool)
    # Core fills unanswered booleans with false in a mixed situation.
    situation = (
        simulation.situation_input
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )

    def answered(record):
        values = (record or {}).get(name)
        if not isinstance(values, dict):
            values = {default: values}
        return any(
            value is not None and (when is None or to_period(when).contains(period))
            for when, value in values.items()
        )

    supplied = [answered(record) for record in situation.get("people", {}).values()]
    if not any(supplied) or person.count % len(supplied):
        # A direct input array supplies every person's answer.
        return np.ones(person.count, dtype=bool)
    return np.tile(supplied, person.count // len(supplied))


def federal_full_time_student(person, period):
    """Apply IRC 152(f)(2) for the child age test and IRC 25B(c)."""
    student = person("is_full_time_student", period)
    secondary = person("is_in_secondary_school", period)
    college = person("is_full_time_college_student", period)
    reported = reported_student_status(person, period)
    presumed = secondary & ~reported & ~college
    default = student | (~reported & (secondary | college))
    if not presumed.any():
        return default

    state = person.household("state_code", period)
    age = person("age", period)
    wa = (state == StateCode.WA) & (age >= 18) & (age <= 20)
    if has_input_for_period(
        person.simulation, "wa_tanf_attends_school_part_time", period
    ):
        default = default & ~(
            presumed & wa & person("wa_tanf_attends_school_part_time", period)
        )

    mt = presumed & (state == StateCode.MT)
    if not mt.any():
        return default
    # Five possible calendar months suffice to retain the presumption.
    # NONE alone can describe equivalent training. ATTENDING identifies
    # elementary or part-time secondary school for this person.
    in_school = person("is_in_k12_school", period)
    excluded = np.zeros(person.count, dtype=int)
    months = period.get_subperiods(MONTH)
    for month in months:
        if has_input_for_period(person.simulation, "mt_tanf_school_attendance", month):
            attendance = person("mt_tanf_school_attendance", month)
            status = attendance.possible_values
            in_school = (
                in_school
                | (attendance == status.ATTENDING)
                | (attendance == status.FULL_TIME_HIGH_SCHOOL)
            )
            excluded += (attendance == status.ATTENDING) | (attendance == status.NONE)
    return default & ~(mt & in_school & (len(months) - excluded < 5))


def meets_age_test_without_state_entries(person, period, parameters):
    """Keep the annual student presumption for Medicaid household rules."""
    p = parameters(period).gov.irs.dependent.ineligible_age
    limit = where(person("is_full_time_student", period), p.student, p.non_student)
    return person("is_qualifying_child_dependent", period) | (
        person("age", period) < limit
    )


class is_qualifying_child_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Is a qualifying child dependent based on age test"
    documentation = """
    A qualifying child must meet the age test under IRC 152(c)(3)(A):
    under 19 at end of year, or under 24 if a full-time student.
    is_irs_qualifying_child applies the disability exception and the
    relationship test separately.
    """
    reference = "https://uscode.house.gov/us/usc/t26/s152/#c-3-A"
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"

    def formula(person, period, parameters):
        age = person("age", period)
        p = parameters(period).gov.irs.dependent.ineligible_age
        student = federal_full_time_student(person, period)
        age_limit = where(student, p.student, p.non_student)
        return age < age_limit
