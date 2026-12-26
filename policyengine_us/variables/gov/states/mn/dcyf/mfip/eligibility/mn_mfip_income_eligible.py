from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income._yearly_countable_income import (
    yearly_countable_income,
)


class mn_mfip_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Minnesota MFIP due to income"
    definition_period = MONTH
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/142G.02#stat.142G.02.42",
        "https://www.revisor.mn.gov/statutes/cite/142G.16#stat.142G.16.1",
        "https://www.revisor.mn.gov/statutes/cite/142G.17#stat.142G.17.7",
    )
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        # Minn. Stat. 142G.16, subd. 1(a): countable income (with the dependent
        # care deduction) "must be below the family wage level". Both sides are
        # yearly amounts in 64-bit, so equality to the cent isn't below.
        p = parameters(period).gov.states.mn.dcyf.mfip.income
        full_ts = spm_unit("mn_mfip_full_transitional_standard", period)
        income = matching_yearly_amount(
            yearly_countable_income(spm_unit, period, parameters),
            spm_unit("mn_mfip_countable_income_for_eligibility", period),
        )
        limit = matching_yearly_amount(
            full_ts.astype(np.float64)
            * p.family_wage_level_multiplier
            * MONTHS_IN_YEAR,
            spm_unit("mn_mfip_family_wage_level", period),
        )
        # The yearly limit is always whole cents. Income can end in half a cent,
        # because half of earnings count, so neither side is rounded to a cent.
        return np.round(income, 4) < np.round(limit, 4)


def matching_yearly_amount(yearly, monthly):
    """The yearly amount, or twelve times a monthly amount that was entered."""
    twelve_months = np.round(monthly.astype(np.float64) * MONTHS_IN_YEAR, 2)
    return where(np.abs(twelve_months - yearly) < 1, yearly, twelve_months)
