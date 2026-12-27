from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wv.dhhr.works.income.earned.wv_works_in_secondary_school import (
    in_secondary_school,
)


class wv_works_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Gross earned income counted by West Virginia WORKS"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.wvlegislature.gov/9-9-3/",
        "https://bfa.wv.gov/media/40020/download?inline#page=583",
    )
    defined_for = StateCode.WV

    def formula(person, period, parameters):
        age_limit = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        under_18 = person("age_in_month", period) < age_limit
        # W. Va. Code 9-9-3(j)(2) leaves out "Earnings of minor children",
        # in school or not.
        dependent_child = person("wv_works_has_specified_relative", period) & ~person(
            "wv_works_is_emancipated", period
        )
        # Manual section 4.5.2.A adds a parent under 18 who is enrolled.
        enrolled = in_secondary_school(person, period)
        exempt = under_18 & (dependent_child | enrolled)
        gross_earned = person("tanf_gross_earned_income", period)
        return where(exempt, 0, gross_earned)
