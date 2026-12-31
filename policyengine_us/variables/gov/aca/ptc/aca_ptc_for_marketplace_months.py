from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_before_filing_gate_by_month import (
    uses_coverage_month_credit,
)


class aca_ptc_for_marketplace_months(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    label = "Available premium tax credit for Marketplace months"
    reference = "https://uscode.house.gov/us/usc/t26/s36B/"

    def formula(tax_unit, period, parameters):
        annual = tax_unit("aca_ptc", period)
        share = tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
        prorated = annual * share
        candidate = (annual > 0) & (share < 1)
        sim = tax_unit.simulation
        if not candidate.any() or has_input_for_period(sim, "aca_ptc", period):
            return prorated

        # The premium formula depends on assigned credit through enrollment.
        # Only read inputs, which can include zeros for unrelated tax units.
        premium = "monthly_selected_marketplace_plan_premium_proxy"
        covered = {
            month: tax_unit(premium, month) > 0
            for month in period.get_subperiods(MONTH)
            if has_input_for_period(sim, premium, month)
        }
        if not covered:
            return prorated
        count = np.sum(list(covered.values()), axis=0)
        matches = candidate & (count == np.rint(share * MONTHS_IN_YEAR))
        if not matches.any():
            return prorated

        income = max_(0, tax_unit("aca_magi", period))
        rate = tax_unit("aca_required_contribution_percentage", period)
        contribution = income * rate / MONTHS_IN_YEAR
        by_month = period.start.year >= 2027 and uses_coverage_month_credit(
            tax_unit, period
        )
        credit = np.zeros(tax_unit.count)
        for month, on_plan in covered.items():
            if (matches & on_plan).any():
                benchmark = tax_unit("aca_ptc_slcsp", month)
                available = max_(0, benchmark - contribution)
                if np.any(by_month):
                    # Each month's award already stops at that month's premium.
                    award = tax_unit("aca_ptc_before_filing_gate_by_month", month)
                    available = where(by_month, award, available)
                credit += where(on_plan, available, 0)
        return where(matches, credit, prorated)
