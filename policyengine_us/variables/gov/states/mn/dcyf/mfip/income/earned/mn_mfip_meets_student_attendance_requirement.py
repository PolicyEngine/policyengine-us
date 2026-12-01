from policyengine_us.model_api import *


class mn_mfip_meets_student_attendance_requirement(Variable):
    value_type = bool
    entity = Person
    label = "Meets MFIP's student attendance requirement in the payment month"
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256P.06#stat.256P.06.2",
        "https://www.revisor.mn.gov/statutes/cite/142G.02#stat.142G.02.45",
        "https://www.revisor.mn.gov/statutes/2015/cite/256J.21/pdf#page=2",
        "https://www.revisor.mn.gov/laws/1997/0/85/#laws.1.13.0",
    )
    defined_for = StateCode.MN

    def formula_1998_01_01(person, period, parameters):
        year = period.this_year
        simulation = person.simulation
        full_time = person("is_full_time_student", year)
        college = person("is_full_time_college_student", year)
        # Use reported attendance when a monthly override is absent.
        # The general full-time student formula imputes K–12 enrollment by age.
        reported_full_time = where(
            has_input_for_period(simulation, "is_full_time_student", year),
            full_time,
            college,
        )
        secondary = person("is_in_secondary_school", year)
        reported_k12 = person("is_in_k12_school", year) & has_input_for_period(
            simulation, "is_in_k12_school", year
        )
        p = parameters(period).gov.states.mn.dcyf.mfip.income
        # The earlier law accepted at least half-time attendance in approved
        # schools. Report qualifying half-time attendance for the payment month.
        return where(
            p.exempt_full_time_minor_students,
            reported_full_time,
            reported_full_time & (secondary | reported_k12),
        )
