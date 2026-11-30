from policyengine_us.model_api import *
from policyengine_us.tools.or_kicker import (
    OR_TAX_BEFORE_CREDITS,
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
        prior_year = period.last_year
        reported = read_or_tax_input(tax_unit, OR_TAX_BEFORE_CREDITS, prior_year)
        if reported is None:
            reported = read_or_tax_input(
                tax_unit, REPORTED_OR_TAX_BEFORE_CREDITS, prior_year
            )
        if reported is None:
            return tax_unit(OR_TAX_BEFORE_CREDITS, period)

        credit = read_or_tax_input(
            tax_unit, "or_credit_for_taxes_paid_to_another_state", prior_year
        )
        if credit is None:
            credit = 0
        supplied = reported >= 0
        net_tax = max_(0, reported - credit)
        if np.all(supplied):
            return net_tax
        return where(supplied, net_tax, tax_unit(OR_TAX_BEFORE_CREDITS, period))
