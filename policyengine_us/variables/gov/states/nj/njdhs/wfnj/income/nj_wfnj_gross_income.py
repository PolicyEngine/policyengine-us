from policyengine_us.model_api import *


class nj_wfnj_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ gross income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        # N.J.A.C. 10:90-3.2 and 3.9(e), PDF pages 85 and 99.
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=85",
    )

    adds = [
        "tanf_gross_earned_income",
        "tanf_gross_unearned_income",
        "nj_wfnj_recurring_workers_compensation",
    ]
