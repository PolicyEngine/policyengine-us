from policyengine_us.model_api import *

# HEPTC can include fractions of a cent. The half-cent tolerance admits
# $9.995 through $10 at the $10 refund threshold without rounding the credit.
# In 2025, $410 - 4% of $10,000.10 gives $9.996 here and $10 using whole
# dollars on IT-140 (2025 booklet, PDF page 18).
CENT_TOLERANCE = 0.005


def _reaches(amount, minimum):
    return amount >= minimum - CENT_TOLERANCE


def _apply_in_order(first, first_minimum, second, second_minimum, liability):
    """Offset tax with one credit, then the other, and refund what may be refunded."""
    first_offset = min_(first, liability)
    second_offset = min_(second, liability - first_offset)
    first_left = first - first_offset
    second_left = second - second_offset
    return (
        first_offset
        + second_offset
        + where(_reaches(first_left, first_minimum), first_left, 0)
        + where(_reaches(second_left, second_minimum), second_left, 0)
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
        # PDF pages 18, 27
        "https://tax.wv.gov/Documents/PIT/2025/it140.PersonalIncomeTaxFormsAndInstructions.2025.pdf#page=18",
    )
    defined_for = StateCode.WV

    def formula_2025_01_01(tax_unit, period, parameters):
        senior_credit = tax_unit("wv_sctc", period)
        homestead_credit = tax_unit("wv_homestead_excess_property_tax_credit", period)
        tax = tax_unit("wv_income_tax_before_refundable_credits", period)

        can_apply = (
            np.isfinite(senior_credit)
            & np.isfinite(homestead_credit)
            & np.isfinite(tax)
            & (senior_credit >= 0)
            & (homestead_credit >= 0)
        )
        senior_credit = where(can_apply, senior_credit, 0)
        homestead_credit = where(can_apply, homestead_credit, 0)
        liability = where(can_apply, max_(tax, 0), 0)

        # W. Va. Code 11-21-21(a)(2)-(3) and 11-21-23(a)-(b) allow each credit
        # "against the taxes imposed by this article" and bar only a refund of
        # less than $10. Neither says which credit pays the tax first, and IT-140
        # line 23 pools them, so split the tax in the way that uses the most.
        p = parameters(period).gov.states.wv.tax.income.credits
        senior_minimum = p.sctc.refund_minimum
        homestead_minimum = p.heptc.refund_minimum
        senior_first = _apply_in_order(
            senior_credit,
            senior_minimum,
            homestead_credit,
            homestead_minimum,
            liability,
        )
        homestead_first = _apply_in_order(
            homestead_credit,
            homestead_minimum,
            senior_credit,
            senior_minimum,
            liability,
        )
        # Sharing the tax can leave both credits a refundable amount when neither
        # order does: $45 and $45 against $40 of tax.
        total = senior_credit + homestead_credit
        both_refundable = (
            _reaches(senior_credit, senior_minimum)
            & _reaches(homestead_credit, homestead_minimum)
            & _reaches(total - liability, senior_minimum + homestead_minimum)
        )
        shared = where(both_refundable, total, 0)
        return max_(max_(senior_first, homestead_first), shared)
