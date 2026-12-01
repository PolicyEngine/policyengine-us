from policyengine_us.model_api import *


class ms_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Mississippi TANF gross earned income after the student disregard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=469",
        # PDF pages 469-470
        "https://www.mdhs.ms.gov/wp-content/uploads/2019/07/TANF-Manual-Revised_7.19.pdf#page=469",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf.income.deductions
        year = period.this_year
        dependent_student = (
            person("is_tax_unit_dependent", year)
            & person("is_full_time_student", year)
            & (person("age", year) < p.student_disregard_age_limit)
        )
        gross_earned = person("tanf_gross_earned_income", period)
        return where(dependent_student, 0, gross_earned)
