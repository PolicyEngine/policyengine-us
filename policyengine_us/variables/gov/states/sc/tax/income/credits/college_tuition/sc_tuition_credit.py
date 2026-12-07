from policyengine_us.model_api import *


class sc_tuition_credit(Variable):
    value_type = float
    entity = Person
    label = "South Carolina tuition tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.scstatehouse.gov/code/t12c006.php",
        "https://www.scstatehouse.gov/Archives/CodeofLaws2016/t12c006.php",
        "https://dor.sc.gov/sites/dor/files/forms/I319_2025.pdf#page=2",
    )
    defined_for = "sc_tuition_credit_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.tax.income.credits.college_tuition
        tuition = person("qualified_tuition_expenses", period)
        # Before 2018, S.C. Code § 12-6-3385(A)(1) capped the credit at a
        # higher amount for four-year institutions than for two-year
        # institutions. From 2018 the two caps are equal.
        four_year = person("four_year_college_student", period)
        cap = where(four_year, p.max_amount.four_year, p.max_amount.two_year)
        return min_(tuition * p.rate, cap)
