from policyengine_us.model_api import *
from policyengine_us.tools.or_kicker import (
    OR_TAX_BEFORE_CREDITS,
    REPORTED_OR_PRIOR_YEAR_TAX,
    REPORTED_OR_TAX_BEFORE_CREDITS,
    read_or_tax_input,
)


class or_tax_before_credits_in_prior_year(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oregon prior-year tax liability for the kicker"
    unit = USD
    documentation = (
        "The Oregon kicker base. Enter the net prior-year liability here "
        "for the year the kicker is claimed, or supply "
        "or_income_tax_before_credits and any "
        "or_credit_for_taxes_paid_to_another_state for the preceding tax "
        "year. An explicit zero counts as supplied tax. Tax units without "
        "supplied prior-year tax use current-year pre-credit tax as a proxy."
    )
    definition_period = YEAR
    reference = "https://www.oregon.gov/dor/forms/FormsPubs/form-or-40-inst_101-040-1_2025.pdf#page=20"
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        direct = read_or_tax_input(tax_unit, REPORTED_OR_PRIOR_YEAR_TAX, period)
        has_direct = direct >= 0 if direct is not None else None
        if has_direct is not None and np.all(has_direct):
            return direct

        prior_year = period.last_year
        reported = read_or_tax_input(tax_unit, OR_TAX_BEFORE_CREDITS, prior_year)
        if reported is None:
            reported = read_or_tax_input(
                tax_unit, REPORTED_OR_TAX_BEFORE_CREDITS, prior_year
            )
        if reported is None:
            fallback = tax_unit(OR_TAX_BEFORE_CREDITS, period)
        else:
            credit = read_or_tax_input(
                tax_unit, "or_credit_for_taxes_paid_to_another_state", prior_year
            )
            if credit is None:
                credit = 0
            supplied = reported >= 0
            net_tax = max_(0, reported - max_(0, credit))
            if np.all(supplied):
                fallback = net_tax
            else:
                fallback = where(
                    supplied, net_tax, tax_unit(OR_TAX_BEFORE_CREDITS, period)
                )

        if has_direct is not None:
            return where(has_direct, direct, fallback)
        return fallback
