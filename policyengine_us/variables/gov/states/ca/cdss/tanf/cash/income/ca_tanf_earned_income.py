from policyengine_us.model_api import *


class ca_tanf_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs gross earned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/calworks/income/income-definitions.html"

    def formula(spm_unit, period, parameters):
        # Monthly amounts are stored in single precision. Add each worker's year in
        # float64 and restore the cents, so storage error cannot build up across
        # months and workers.
        annual_by_person = sum(
            spm_unit.members("ca_tanf_earned_income_person", month).astype(np.float64)
            for month in period.get_subperiods(MONTH)
        )
        return spm_unit.sum(np.round(annual_by_person, 2))
