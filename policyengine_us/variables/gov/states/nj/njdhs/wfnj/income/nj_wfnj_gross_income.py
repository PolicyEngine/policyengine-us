from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    after_support_paid,
    deemed_income,
    yearly,
)


class nj_wfnj_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ gross income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        # N.J.A.C. 10:90-3.8(a), 10:90-3.8(g)1, 10:90-3.12 and 10:90-3.19(a)7
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=95",
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=96",
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=109",
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=127",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        in_unit = person("nj_wfnj_unit_member", period)
        settled = person.spm_unit("nj_wfnj_family_settled", period)
        exempt = person("nj_wfnj_exempt_student_earner", period) & settled
        # The initial test takes no earned income disregard (10:90-3.8(a)).
        earned = yearly(person("tanf_gross_earned_income", period)) * ~exempt
        unearned = yearly(person("nj_wfnj_unearned_income", period))
        income = (
            spm_unit.sum((earned + unearned) * in_unit)
            + yearly(spm_unit("nj_wfnj_child_support", period))
            + deemed_income(spm_unit, period, earned)
        )
        return after_support_paid(spm_unit, period, income) / MONTHS_IN_YEAR
