from policyengine_us.model_api import *


class nj_wfnj_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "New Jersey WFNJ unearned income per person, without child support"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    # N.J.A.C. 10:90-3.9(e)
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=99"
    adds = ["tanf_gross_unearned_income", "nj_wfnj_monthly_workers_compensation"]
    subtracts = ["child_support_received"]
