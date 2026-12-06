from policyengine_us.model_api import *


class nj_wfnj_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ gross income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=109"  # N.J.A.C. 10:90-3.12(d)

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        deeming_parent = person("nj_wfnj_deeming_parent", period)
        gross = add(
            person, period, ["tanf_gross_earned_income", "tanf_gross_unearned_income"]
        )
        deemed = spm_unit("nj_wfnj_deemed_income", period)
        return spm_unit.sum(where(deeming_parent, 0, gross)) + deemed
