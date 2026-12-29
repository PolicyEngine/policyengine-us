from policyengine_us.model_api import *


class dc_gac_is_minor(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Is a minor under DC General Assistance for Children rules"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/laws/docs/12-241.pdf#page=4",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-201.01#(5A)",
        "https://lims.dccouncil.gov/downloads/LIMS/29355/Signed_Act/B20-0199-SignedAct.pdf?Id=104024#page=140",
    )

    def formula_1999_04_20(person, period, parameters):
        expected_to_graduate = person("dc_gac_expected_to_graduate_by_19", period)
        return is_minor(person, period, parameters, expected_to_graduate)

    def formula_2013_10_01(person, period, parameters):
        return is_minor(person, period, parameters, True)


def is_minor(person, period, parameters, meets_graduation_requirement):
    p = parameters(period).gov.states.dc.dhs.tanf.age_threshold
    age = person("age_in_month", period)
    year = period.this_year
    full_time_secondary_student = person("is_full_time_student", year) & person(
        "is_in_secondary_school", year
    )
    return (age < p.minor_child) | (
        (age < p.student_dependent)
        & full_time_secondary_student
        & meets_graduation_requirement
    )
