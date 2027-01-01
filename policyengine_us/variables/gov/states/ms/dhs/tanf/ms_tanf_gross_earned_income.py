from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._age_limit import (
    under_student_age_limit,
)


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
        share = person("ms_tanf_income_share", period)
        # Half-time enrollment qualifies even for a full-time employee.
        dependent_student = (
            under_student_age_limit(person, period, p.student_disregard_age_limit)
            & person("ms_tanf_attends_school_at_least_half_time", period)
            & ~person("ms_tanf_is_payee", period)
        )
        gross_earned = person("tanf_gross_earned_income", period)
        return where(dependent_student, 0, gross_earned * share)
