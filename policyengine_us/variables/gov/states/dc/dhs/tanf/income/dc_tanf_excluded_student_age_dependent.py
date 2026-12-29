from policyengine_us.model_api import *


class dc_tanf_excluded_student_age_dependent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Dependent outside the DC TANF assistance unit under the student age rule"
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(a)"
    defined_for = "dc_tanf_immigration_status_eligible_person"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs.tanf.age_threshold
        age = person("age_in_month", period)
        student_age = (age >= p.minor_child) & (age < p.student_dependent)
        dependent = person("is_tax_unit_dependent", period)
        eligible_child = person("dc_pap_eligible_child", period)
        eligible_for_tanf = person("dc_tanf_demographic_eligible_person", period)
        eligible_for_gac = person("dc_gac_eligible_child", period)
        parent = person("is_parent", period)
        return (
            student_age
            & dependent
            & ~(eligible_child | eligible_for_tanf | eligible_for_gac | parent)
        )
