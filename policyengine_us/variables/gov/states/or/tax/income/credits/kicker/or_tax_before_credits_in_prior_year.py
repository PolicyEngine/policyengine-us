from policyengine_us.model_api import *
from policyengine_us.tools.or_kicker import (
    OR_MISSING_REPORTED_THRESHOLD,
    OR_OTHER_STATE_CREDIT,
    OR_TAX_BEFORE_CREDITS,
    REPORTED_OR_OTHER_STATE_CREDIT,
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
    reference = (
        "https://www.oregon.gov/dor/forms/FormsPubs/form-or-40-inst_101-040-1_2025.pdf#page=20",
        "https://oregon.public.law/statutes/ors_291.349",
    )
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        direct = read_or_tax_input(tax_unit, REPORTED_OR_PRIOR_YEAR_TAX, period)
        has_direct = (
            direct > OR_MISSING_REPORTED_THRESHOLD if direct is not None else None
        )
        if has_direct is not None and np.all(has_direct):
            return direct

        # ORS 291.349(5)(c): preceding tax year (preserves fiscal-year start month).
        prior_year = period.offset(-1, YEAR)
        pub_var = tax_unit.simulation.tax_benefit_system.variables.get(
            OR_TAX_BEFORE_CREDITS
        )
        if pub_var is not None and getattr(pub_var, "is_neutralized", False):
            reported = None
        else:
            reported = read_or_tax_input(tax_unit, OR_TAX_BEFORE_CREDITS, prior_year)
            if reported is None:
                reported = read_or_tax_input(
                    tax_unit, REPORTED_OR_TAX_BEFORE_CREDITS, prior_year
                )
        if reported is None:
            fallback = tax_unit(OR_TAX_BEFORE_CREDITS, period)
        else:
            cred_var = tax_unit.simulation.tax_benefit_system.variables.get(
                OR_OTHER_STATE_CREDIT
            )
            if cred_var is not None and getattr(cred_var, "is_neutralized", False):
                credit = 0
            else:
                credit = read_or_tax_input(tax_unit, OR_OTHER_STATE_CREDIT, prior_year)
                if credit is None:
                    rep_credit = read_or_tax_input(
                        tax_unit, REPORTED_OR_OTHER_STATE_CREDIT, prior_year
                    )
                    if rep_credit is not None:
                        credit = where(
                            rep_credit > OR_MISSING_REPORTED_THRESHOLD,
                            rep_credit,
                            0,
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
