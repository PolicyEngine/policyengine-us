from policyengine_us.model_api import *


def outside_unit_by_student_age(person, period, parameters):
    """A dependent of student age who is no qualifying child, parent or applicant.

    dc_tanf_is_assistance_unit_member reads this too, so it can't read a variable
    that asks who is in the unit.
    """
    p = parameters(period).gov.states.dc.dhs.tanf.age_threshold
    age = person("age_in_month", period)
    student_age = (age >= p.minor_child) & (age < p.student_dependent)
    return (
        student_age
        & person("is_tax_unit_dependent", period)
        & person("dc_tanf_immigration_status_eligible_person", period)
        & ~person("dc_pap_eligible_child", period)
        & ~person("dc_gac_eligible_child", period)
        & ~person("is_pregnant", period)
        & ~person("is_parent", period)
    )


class dc_tanf_excluded_student_age_dependent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Dependent outside the DC TANF assistance unit under the student age rule"
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(a)"
    defined_for = "dc_tanf_immigration_status_eligible_person"

    def formula(person, period, parameters):
        return outside_unit_by_student_age(person, period, parameters)
