from policyengine_us.model_api import *


class de_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Delaware TANF gross earned income per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=6",
        # PDF pages 37-38
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=37",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/tanf_ffy2012_stateplan.pdf#page=5",
    )
    defined_for = StateCode.DE

    def formula(person, period, parameters):
        return person("tanf_gross_earned_income", period)

    def formula_2011_10_01(person, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        year = period.this_year
        age = person("age", year)
        is_dependent = person("is_tax_unit_dependent", year)
        # Full-time secondary attendance stands in for graduating before age 19.
        is_student = person("is_in_secondary_school", year) & person(
            "is_full_time_student", year
        )
        is_dependent_child = is_dependent & (
            age < where(is_student, p.student, p.non_student)
        )
        earnings = person("tanf_gross_earned_income", period)
        return where(is_dependent_child, 0, earnings)
