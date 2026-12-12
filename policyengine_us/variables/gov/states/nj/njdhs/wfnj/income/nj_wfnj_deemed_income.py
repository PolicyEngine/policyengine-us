from policyengine_us.model_api import *


class nj_wfnj_deemed_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ unearned income deemed from immigration-ineligible parents"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=119"  # N.J.A.C. 10:90-3.16(b)

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        deeming_parent = person("nj_wfnj_deeming_parent", period)
        earned = person("nj_wfnj_countable_earned_income_person", period)
        unearned = person("tanf_gross_unearned_income", period)
        support = add(person, period, ["child_support_expense", "alimony_expense"])
        return max_(
            spm_unit.sum(where(deeming_parent, earned + unearned - support, 0)), 0
        )
