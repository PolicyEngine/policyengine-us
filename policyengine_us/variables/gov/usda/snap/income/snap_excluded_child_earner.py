from policyengine_us.model_api import *


class snap_excluded_child_earner(Variable):
    value_type = bool
    entity = Person
    label = "Excluded child earner"
    documentation = (
        "Whether this person is a child whose earned income is excluded from "
        "SNAP: under 18, an elementary or secondary school student, and living "
        "with a parent or under the parental control of another household "
        "member. An adult in the same SNAP unit stands in for that condition, "
        "so a minor with no adult in their household has their earnings "
        "counted."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/7/2014#d_7",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(7)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.snap.income
        age = person("age_in_month", period)
        is_in_k12_school = person("is_in_k12_school", period)
        age_eligible = age <= p.child_income_exclusion_age
        # 7 CFR 273.9(c)(7) excludes the earnings of a student under 18 "who
        # lives with a natural, adoptive, or stepparent or under the parental
        # control of a household member other than a parent". A household
        # member aged 18 or older, whether a parent or another adult, stands
        # in for that condition; the model doesn't record parental control.
        is_adult = age >= p.child_income_exclusion_age + 1
        has_adult_in_unit = person.spm_unit.sum(is_adult) > 0
        return is_in_k12_school & age_eligible & has_adult_in_unit
