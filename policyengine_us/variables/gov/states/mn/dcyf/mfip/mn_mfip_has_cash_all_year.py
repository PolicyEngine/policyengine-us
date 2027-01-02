from policyengine_us.model_api import *


class mn_mfip_has_cash_all_year(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Minnesota family has MFIP cash in every month of the year"
    documentation = (
        "Whether income leaves the family MFIP cash in all twelve months, before a "
        "rent subsidy counts. Only such a family gets MFIP's food part in place of "
        "SNAP, and the housing assistance grant. In a year with a month without "
        "cash a family could choose between SNAP and MFIP with food only. The "
        "model doesn't compare them, so the family keeps its MFIP cash and the "
        "regular SNAP amount for the whole year."
    )
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.2"
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        every_month = True
        for month in period.get_subperiods(MONTH):
            cash = spm_unit("mn_mfip_cash_before_rent_subsidy", month)
            # Less than a cent a month isn't a payment, as in mn_mfip.
            paid = np.round(cash.astype(np.float64), 3) >= 0.01
            every_month = every_month & paid
        return every_month
