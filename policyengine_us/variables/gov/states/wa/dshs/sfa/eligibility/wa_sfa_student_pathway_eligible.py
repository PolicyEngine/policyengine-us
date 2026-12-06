from policyengine_us.model_api import *


class wa_sfa_student_pathway_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Washington SFA student pathway eligible"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        # WAC 388-400-0010(2)(c): SFA pathway for 19-20 year old students.
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0010",
        # WAC 388-404-0005(3): student definition for the SFA pathway.
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
    )

    def formula(person, period, parameters):
        age = person("age", period.this_year)
        p = parameters(period).gov.states.wa.dshs.sfa.student_pathway
        in_age_range = p.age_eligible.calc(age)
        # This input includes secondary-level vocational training.
        in_secondary = person("is_in_secondary_school", period.this_year)
        meets_participation = person(
            "wa_sfa_meets_secondary_participation_requirements", period
        )
        receives_special_education = person("wa_sfa_receives_special_education", period)
        completed = person("wa_sfa_has_completed_education_program", period)
        return (
            in_age_range
            & ((in_secondary & meets_participation) | receives_special_education)
            & ~completed
        )
