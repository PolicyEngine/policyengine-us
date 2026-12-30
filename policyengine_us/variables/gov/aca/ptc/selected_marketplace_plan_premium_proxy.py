from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.monthly_selected_marketplace_plan_premium_proxy import (
    MISSING_PLAN_PREMIUM,
)


class selected_marketplace_plan_premium_proxy(Variable):
    value_type = float
    default_value = MISSING_PLAN_PREMIUM
    entity = TaxUnit
    label = "Selected marketplace plan premium proxy"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The sum of the monthly premiums, with an estimate for each month "
        "without an entry. Those months count as zero if the months with a "
        "positive entry fill the year outside family Medicaid, the condition "
        "under which used_aca_ptc sums monthly credits."
    )

    def formula(tax_unit, period, parameters):
        sim = tax_unit.simulation
        name = "monthly_selected_marketplace_plan_premium_proxy"
        months = period.get_subperiods(MONTH)
        premiums = max_(0, np.stack([tax_unit(name, month) for month in months]))
        total = premiums.sum(axis=0)
        entered = np.array([has_input_for_period(sim, name, month) for month in months])
        # A yearly entry keeps the credit at its yearly limit, so the premium
        # keeps its estimates too.
        yearly_credit = any(
            has_input_for_period(sim, credit, period)
            for credit in (
                "aca_ptc",
                "aca_ptc_for_marketplace_months",
                "aca_ptc_coverage_family_premium",
            )
        )
        if yearly_credit or not entered.any() or not premiums[~entered].any():
            return total
        paid = premiums[entered]
        share = tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
        matches = (paid > 0).sum(axis=0) == np.rint(share * MONTHS_IN_YEAR)
        return where(matches, paid.sum(axis=0), total)
