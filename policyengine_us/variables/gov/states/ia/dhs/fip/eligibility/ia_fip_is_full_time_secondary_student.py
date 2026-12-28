from policyengine_us.model_api import *


class ia_fip_is_full_time_secondary_student(Variable):
    value_type = bool
    entity = Person
    label = "Iowa FIP full-time secondary or equivalent student"
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=10"
    )
    documentation = (
        "Supply school-certified attendance when known. Otherwise ages 5 to 17 "
        "count as in school unless is_in_k12_school says they aren't, and from "
        "18 is_in_secondary_school decides. A person in "
        "school is full-time if the shared full-time indicator says "
        "so, or from age 18, where that indicator's K-12 assumption stops. From "
        "that age only this variable can record part-time attendance. Once "
        "supplied for one person, it must be supplied for every student."
    )

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        past_k12_assumption = person("age", year) >= p.non_student
        # The K-12 default goes by the yearly age, so it ends at 18 by month too.
        in_k12 = person("is_in_k12_school", year) & (
            person("ia_fip_age_at_month_start", period) < p.non_student
        )
        return (person("is_in_secondary_school", year) | in_k12) & (
            person("is_full_time_student", year) | past_k12_assumption
        )
