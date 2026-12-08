from policyengine_us.model_api import *


class nj_wfnj_recurring_workers_compensation(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Jersey WFNJ recurring workers' compensation income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        # N.J.A.C. 10:90-3.9(e) and 3.11, PDF pages 99 and 105-106.
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=99",
    )

    def formula(spm_unit, period, parameters):
        monthly = spm_unit.members("nj_wfnj_monthly_workers_compensation", period)
        annual_proxy = spm_unit.members("workers_compensation", period.this_year) / 12
        return spm_unit.sum(max_(where(monthly == -1, annual_proxy, monthly), 0))
