from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income._yearly_countable_income import (
    twelve_months,
    yearly_countable_income,
)

COUNTABLE_INCOME = "mn_mfip_countable_income_for_eligibility"
# The monthly amounts that lead to it. An entry for one of them reaches the
# monthly total, but not the total from yearly sources.
INCOME_STEPS = (
    COUNTABLE_INCOME,
    "mn_mfip_countable_earned_income_for_eligibility",
    "mn_mfip_countable_earned_income",
    "mn_mfip_earned_income_after_flat_disregard",
    "tanf_gross_earned_income",
    "mn_mfip_countable_unearned_income",
    "mn_mfip_gross_unearned_income",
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
        # yearly amounts in 64-bit, so equality to the cent isn't below. A monthly
        # amount that was entered counts twelve times.
        simulation = spm_unit.simulation
        if any(has_input_for_period(simulation, step, period) for step in INCOME_STEPS):
            income = twelve_months(spm_unit, COUNTABLE_INCOME, period)
        else:
            income = yearly_countable_income(spm_unit, period, parameters)
        if has_input_for_period(simulation, "mn_mfip_family_wage_level", period):
            limit = twelve_months(spm_unit, "mn_mfip_family_wage_level", period)
        else:
            p = parameters(period).gov.states.mn.dcyf.mfip.income
            full_ts = spm_unit("mn_mfip_full_transitional_standard", period)
            limit = (
                full_ts.astype(np.float64)
                * p.family_wage_level_multiplier
                * MONTHS_IN_YEAR
            )
        # The yearly limit is always whole cents. Income can end in half a cent,
        # because half of earnings count, so neither side is rounded to a cent.
        return np.round(income, 4) < np.round(limit, 4)
