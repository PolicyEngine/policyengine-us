from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import in_k12_school


class snap_attends_secondary_school(Variable):
    value_type = bool
    entity = Person
    label = "Confirmed secondary school attendance for SNAP"
    documentation = (
        "When is_in_k12_school is false, enter true here and for "
        "is_in_secondary_school if this person attends secondary school. "
        "Leave this false for equivalent training outside school."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#d-7",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(7)",
    )


class snap_excluded_child_earner(Variable):
    value_type = bool
    entity = Person
    label = "Excluded child earner"
    documentation = (
        "Whether this person is a child whose earned income is excluded from "
        "SNAP: under 18, an elementary or secondary school student, and living "
        "with a parent or under the parental control of another household "
        "member. An adult in the same SPM unit stands in for that condition, "
        "so a minor with no adult in their household has their earnings "
        "counted. If K–12 is false, both is_in_secondary_school and "
        "snap_attends_secondary_school must be true. Equivalent training "
        "outside school alone does not establish attendance."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/7/2014#d_7",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(7)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.usda.snap.income
        age = person("age_in_month", period)
        # Somebody without an entry keeps the default, whoever else has one.
        is_in_k12_school = in_k12_school(person, period)
        secondary = person("is_in_secondary_school", period.this_year)
        confirmed = person("snap_attends_secondary_school", period.this_year)
        in_school = is_in_k12_school | (secondary & confirmed)
        age_eligible = age <= p.child_income_exclusion_age
        # 7 CFR 273.9(c)(7) excludes the earnings of a student under 18 "who
        # lives with a natural, adoptive, or stepparent or under the parental
        # control of a household member other than a parent". A household
        # member aged 18 or older, whether a parent or another adult, stands
        # in for that condition; the model doesn't record parental control.
        is_adult = age >= p.child_income_exclusion_age + 1
        has_adult_in_unit = person.spm_unit.sum(is_adult) > 0
        return in_school & age_eligible & has_adult_in_unit
