from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._newest_entry import newest_entry
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)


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


class is_eitc_qualifying_child(Variable):
    value_type = bool
    entity = Person
    label = "Is an EITC qualifying child before the identification requirement"
    documentation = """
    IRC 32(c)(3)(A) applies IRC 152(c) without the dependency transfer
    under IRC 152(e). A qualifying child must live with the filer for
    more than half the year, including applicable exceptions. The taxpayer
    identification number requirement of IRC 32(c)(3)(D) is applied by each
    credit, because some states accept an ITIN where the federal credit
    requires a Social Security number.

    The age test differs from is_irs_qualifying_child in two cases: a state
    entry shows that a pupil studies part-time, or a student left
    is_full_time_student blank and somebody else answered it. Filing status,
    dependent exemptions and Medicaid keep reading is_irs_qualifying_child.
    """
    definition_period = YEAR
    reference = (
        # IRC 32(c)(3)(A) applies the IRC 152(c) qualifying-child definition.
        "https://uscode.house.gov/us/usc/t26/s32/#c-3-A",
        # IRC 152(c)(2) is the relationship test.
        "https://uscode.house.gov/us/usc/t26/s152/#c-2",
        # IRC 152(c)(3)(B) waives the age test for permanently and totally disabled individuals.
        "https://uscode.house.gov/us/usc/t26/s152/#c-3-B",
        # IRC 152(f)(2) defines a student.
        "https://uscode.house.gov/us/usc/t26/s152/#f-2",
    )

    def formula(person, period, parameters):
        # IRC 32(c)(3)(A) applies 152(c), so the child must live with the filer.
        resident = newest_entry(
            person, "eitc_child_lived_with_taxpayer_more_than_half_year", period
        )
        child = person("is_irs_qualifying_child", period)
        student = federal_full_time_student(person, period)
        changed = student != person("is_full_time_student", period)
        released = newest_entry(person, "eitc_dependency_claim_released", period)
        if not (changed.any() or released.any()):
            return resident & child
        p = parameters(period).gov.irs.dependent.ineligible_age
        age_limit = where(student, p.student, p.non_student)
        meets_age_test = (person("age", period) < age_limit) | person(
            "is_permanently_and_totally_disabled", period
        )
        meets_tests = meets_age_test & ~fails_child_relationship_test(person, period)
        claimed_child = where(
            changed, person("is_tax_unit_dependent", period) & meets_tests, child
        )
        # IRC 152(e) moves only the claim, not the qualifying child.
        released_child = (
            released & ~person("is_tax_unit_head_or_spouse", period) & meets_tests
        )
        return resident & (claimed_child | released_child)
