from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_coverage_family_premium import (
    coverage_family_selected_plan_premium,
)
from policyengine_us.variables.gov.aca.ptc.aca_ptc_for_marketplace_months import (
    matched_monthly_credits,
)


def used_credit_for_marketplace_months(
    tax_unit, period, parameters, annual_minimum=None
):
    """Apply the enrollment premium cap after assignment, once per plan month."""
    available = tax_unit("aca_ptc_for_marketplace_months", period)
    premium = tax_unit("aca_ptc_coverage_family_premium", period)
    share = tax_unit("marketplace_share_of_year_outside_family_medicaid", period)
    minimum = 0
    if annual_minimum is not None:
        premium = max_(0, premium - annual_minimum * share)
        minimum = annual_minimum / MONTHS_IN_YEAR
    fallback = min_(available, premium)
    # Annual overrides do not tell us how to split the amount across months.
    if any(
        has_input_for_period(tax_unit.simulation, name, period)
        for name in (
            "aca_ptc_coverage_family_premium",
            "aca_ptc_for_marketplace_months",
        )
    ):
        return fallback

    matches, credits = matched_monthly_credits(
        tax_unit, period, tax_unit("aca_ptc", period), share
    )
    if not credits:
        return fallback
    premiums = coverage_family_selected_plan_premium(
        tax_unit, period, parameters, monthly=True
    )
    used = np.zeros(tax_unit.count)
    for month, credit in credits.items():
        used += min_(credit, max_(0, premiums[month] - minimum))
    return where(matches, used, fallback)


class used_aca_ptc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Used ACA premium tax credit for Marketplace months"
    documentation = (
        "When positive entered plan months match the months left after family "
        "Medicaid, sum the lesser of each month's coverage-family premium and "
        "benchmark less one twelfth of the required contribution, floored at zero "
        "(26 USC 36B(b)(1)-(2), 26 CFR 1.36B-3(d)(1)). Otherwise, or without "
        "a monthly split, cap the available credit at the annual family premium. "
        "The calculated "
        "selected premium is zero without modeled Marketplace enrollment. "
        "A supplied enrollment premium can still apply. Household net income "
        "and household tax count this credit through premium_tax_credit_in_force. "
        "Sum used_aca_ptc across tax units for total credits received and "
        "their federal cost."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/cfr/text/26/1.36B-3#d_1"

    def formula(tax_unit, period, parameters):
        return used_credit_for_marketplace_months(tax_unit, period, parameters)
