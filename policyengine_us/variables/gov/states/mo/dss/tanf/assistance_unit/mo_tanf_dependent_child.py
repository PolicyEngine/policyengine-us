from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class mo_tanf_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF dependent child"
    documentation = (
        "A secondary student who meets the age limit can qualify as a "
        "dependent child through a named parent living in the same home "
        "or through tax dependency. Secondary-school attendance represents "
        "full-time study with expected completion before age 19."
    )
    definition_period = MONTH
    reference = ("https://revisor.mo.gov/main/OneSection.aspx?section=208.040",)
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # Use the existing TANF age limits for RSMo 208.040.1(1).
        age = person("monthly_age", period)
        student = person("is_in_secondary_school", period.this_year)
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age_eligible = age < where(student, p.student, p.non_student)
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        under_18 = person("is_child", period.this_year)
        first, second = co_resident_parent_indices(person, period.this_year)
        student_with_parent = student & ((first >= 0) | (second >= 0))
        return age_eligible & (is_dependent | under_18 | student_with_parent)
