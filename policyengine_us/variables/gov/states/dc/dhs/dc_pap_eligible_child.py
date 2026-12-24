from policyengine_us.model_api import *


class dc_pap_eligible_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible child for DC Public Assistance Programs based on demographics"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-201.01#(5A)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.18",
    )
    defined_for = "dc_tanf_immigration_status_eligible_person"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.dhs.tanf.age_threshold
        age = person("age_in_month", period)
        dependent = person("is_tax_unit_dependent", period)
        full_time_secondary_student = person(
            "dc_pap_full_time_secondary_student", period
        )
        graduates_by_19 = person("dc_pap_expected_to_graduate_by_19", period)
        qualifies_for_student_limit = full_time_secondary_student & where(
            p.student_limit_requires_graduation_by_19, graduates_by_19, True
        )
        age_limit = where(
            qualifies_for_student_limit, p.student_dependent, p.minor_child
        )

        return dependent & (age < age_limit)
