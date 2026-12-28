from policyengine_us.model_api import *


class ctc_phase_in(Variable):
    value_type = float
    entity = TaxUnit
    label = "CTC phase-in"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s24/#d",
        "https://uscode.house.gov/us/usc/t26/s24/#k-2-B-ii",
    )

    def formula(tax_unit, period, parameters):
        ctc = parameters(period).gov.irs.credits.ctc
        relevant_earnings = tax_unit("ctc_phase_in_relevant_earnings", period)
        # The other part of the "lesser of" statement is: "the amount by which [the non-refundable CTC]
        # would increase if [tax liability] increased by tax_increase", where tax_increase is the greater of:
        # - the phase-in amount
        # - Social Security tax minus the EITC
        # First, we find tax_increase:

        social_security_tax = tax_unit("ctc_social_security_tax", period)
        eitc = tax_unit("eitc", period)
        social_security_excess = max_(0, social_security_tax - eitc)
        qualifying_children = tax_unit("ctc_qualifying_children", period)
        pr = parameters(period).gov.territories.pr.tax.income.credits.refundable_ctc
        min_children = where(
            tax_unit("has_home_in_puerto_rico_for_federal_credits", period),
            pr.min_children,
            ctc.refundable.phase_in.min_children_for_ss_taxes_minus_eitc,
        )
        return where(
            qualifying_children < min_children,
            relevant_earnings,
            max_(relevant_earnings, social_security_excess),
        )
