from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wv.tax.income.credits.heptc.wv_heptc_coordination_available import (
    _uses_verified_property_tax_facts,
)


class wv_property_tax_credits_applied(Variable):
    """Apply property tax credits against shared liability and tested refunds."""

    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    label = "West Virginia property tax credits applied against income tax"
    reference = (
        "https://code.wvlegislature.gov/11-21-21/",
        "https://code.wvlegislature.gov/11-21-23/",
    )
    defined_for = StateCode.WV

    def formula_2025_01_01(tax_unit, period, parameters):
        available = tax_unit("wv_property_tax_credits_applied_available", period)
        senior_credit = tax_unit("wv_sctc", period)
        homestead_credit = tax_unit("wv_homestead_excess_property_tax_credit", period)
        tax = tax_unit("wv_income_tax_before_refundable_credits", period)

        coordinated = tax_unit("wv_heptc_coordination_available", period)
        uses_verified_facts = _uses_verified_property_tax_facts(tax_unit, period)
        homestead_eligible = tax_unit(
            "wv_homestead_excess_property_tax_credit_eligible", period
        )
        ordinary = (
            ~(coordinated | uses_verified_facts)
            & homestead_eligible
            & (senior_credit == 0)
            & np.isfinite(homestead_credit)
            & (homestead_credit >= 0)
            & np.isfinite(tax)
        )
        can_apply = available | ordinary
        senior_credit = where(can_apply, senior_credit, 0)
        homestead_credit = where(can_apply, homestead_credit, 0)
        liability = where(can_apply, max_(tax, 0), 0)

        # Use the statutory calculation order to allocate the single tax balance.
        senior_offset = min_(senior_credit, liability)
        homestead_offset = min_(homestead_credit, liability - senior_offset)
        senior_remainder = senior_credit - senior_offset
        homestead_remainder = homestead_credit - homestead_offset

        p = parameters(period).gov.states.wv.tax.income.credits
        senior_refund = where(
            senior_remainder >= p.sctc.refund_minimum, senior_remainder, 0
        )
        homestead_refund = where(
            homestead_remainder >= p.heptc.refund_minimum, homestead_remainder, 0
        )
        return senior_offset + homestead_offset + senior_refund + homestead_refund
