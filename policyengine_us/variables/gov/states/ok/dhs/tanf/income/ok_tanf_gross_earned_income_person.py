from policyengine_us.model_api import *


class ok_tanf_gross_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma TANF gross earned income after the student exclusion"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/340-10%20Circulation%20AFS%20TANF%20Perm.pdf#page=33",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2022-perms/22-10%20Circulation.pdf#page=36",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/policy/proposed-policy/2025-perms/25-10%20circ.pdf#page=27",
    )
    defined_for = StateCode.OK

    def formula(person, period, parameters):
        earnings = person("tanf_gross_earned_income", period)
        p = parameters(period).gov.states.ok.dhs.tanf.income
        if not p.student_earnings_disregard:
            return earnings

        year = period.this_year
        full_time = person("is_full_time_student", year)
        full_time_secondary = full_time & person("is_in_secondary_school", year)
        age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        child = person("age", year) < where(
            full_time_secondary, age_limit.student, age_limit.non_student
        )
        # A minor who heads a family is not a dependent child in the case.
        dependent = person("is_tax_unit_dependent", year)
        return where(child & full_time & dependent, 0, earnings)
