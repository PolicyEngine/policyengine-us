from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)


class nv_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Dependent child in the Nevada TANF assistance unit"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/chapter-a-300--household-determination-nov-2024-ada.pdf#page=6",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/tanf/TANF_State_Plan_FINAL__Effective_12.31.20.pdf#page=12",
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-II/part-260/subpart-A/section-260.30",
    )
    documentation = (
        "Presume an 18-year-old full-time secondary student will finish on "
        "time. Supply false if the student is expected to finish too late."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = each_age_in_month(person, period)
        year = period.this_year
        secondary_school = person("is_in_secondary_school", year) | person(
            "is_in_k12_school", year
        )
        full_time_secondary = secondary_school & where(
            reported(person, "is_full_time_student", year),
            person("is_full_time_student", year),
            True,
        )
        child_age = (age < p.non_student) | ((age < p.student) & full_time_secondary)
        return person("nv_tanf_is_assistance_unit_member", period) & child_age
