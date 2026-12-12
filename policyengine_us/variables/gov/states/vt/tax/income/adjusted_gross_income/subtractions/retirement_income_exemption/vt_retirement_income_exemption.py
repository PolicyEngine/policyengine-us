from policyengine_us.model_api import *


class vt_retirement_income_exemption(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Vermont retirement income exemption"
    reference = (
        "https://legislature.vermont.gov/statutes/section/32/151/05811",  # Titl. 32 V.S.A. § 5811(21)(B)(iv)
        "https://legislature.vermont.gov/statutes/section/32/151/05830e",  # Titl. 32 V.S.A. § 5830e
        "https://tax.vermont.gov/sites/tax/files/documents/IN-112%20Instr-2022.pdf#page=3",  # Instruction for 2022 SCHEDULE IN-112 - RETIREMENT INCOME EXEMPTION WORKSHEET
        "https://tax.vermont.gov/individuals/seniors-and-retirees",  # Instruction for exemption from different retirement system
    )
    unit = USD
    documentation = (
        "Vermont retirement benefits exempt from Vermont taxation. Beginning in "
        "2025, the military retirement and survivor benefit exclusion may be "
        "combined with one eligible nonmilitary retirement exclusion."
    )
    defined_for = "vt_retirement_income_exemption_eligible"

    def formula(tax_unit, period, parameters):
        # Get social security amount
        tax_unit_taxable_social_security = tax_unit(
            "tax_unit_taxable_social_security", period
        )
        # Get vt retirement income exclusion from military retirement system
        vt_military_retirement_pay_exclusion = tax_unit(
            "vt_military_retirement_pay_exclusion", period
        )
        # Get vt retirement income exclusion from CSRS
        vt_csrs_retirement_pay_exclusion = tax_unit(
            "vt_csrs_retirement_pay_exclusion", period
        )
        filing_status = tax_unit("filing_status", period)
        agi = tax_unit("adjusted_gross_income", period)
        p = parameters(period).gov.states.vt.tax.income.agi.retirement_income_exemption

        if p.military_retirement.income_based_structure.in_effect:
            # Act 71, Secs. 3 and 6 (32 V.S.A. § 5830e(e)): beginning in 2025,
            # filers can claim the military exclusion alongside one nonmilitary
            # exclusion. Compare Social Security and CSRS after their phaseouts.
            ss_share = _exemption_share(
                agi, filing_status, p.social_security.reduction, p.divisor
            )
            csrs_share = _exemption_share(
                agi, filing_status, p.csrs.reduction, p.divisor
            )
            nonmilitary_exemption = max_(
                tax_unit_taxable_social_security * ss_share,
                vt_csrs_retirement_pay_exclusion * csrs_share,
            )
            military_exemption = max_(0, vt_military_retirement_pay_exclusion)
            return military_exemption + nonmilitary_exemption

        # Through 2024, filers elect a single retirement exclusion.
        larger_retirement_income = max_(
            tax_unit_taxable_social_security,
            vt_military_retirement_pay_exclusion,
        )
        chosen_retirement_income = max_(
            larger_retirement_income, vt_csrs_retirement_pay_exclusion
        )
        use_ss = tax_unit_taxable_social_security == chosen_retirement_income
        reduction_start = where(
            use_ss,
            p.social_security.reduction.start[filing_status],
            p.csrs.reduction.start[filing_status],
        )
        reduction_end = where(
            use_ss,
            p.social_security.reduction.end[filing_status],
            p.csrs.reduction.end[filing_status],
        )
        # List of partial qualified tax unit(SECTION II)
        partial_qualified = (
            (agi >= reduction_start)
            & (agi < reduction_end)
            & (chosen_retirement_income != 0)
        )
        # Calculate the exemption ratio
        partial_exemption_ratio = max_(reduction_end - agi, 0) / p.divisor
        # Round the exemption ratio to two decimal point
        partial_exemption_ratio = round_(partial_exemption_ratio, 2)
        # The exemption ratio should be below one
        partial_exemption_ratio = min_(partial_exemption_ratio, 1)
        # Calculate the partial exemption amount.
        partial_exemption = chosen_retirement_income * partial_exemption_ratio
        return where(partial_qualified, partial_exemption, chosen_retirement_income)


def _exemption_share(agi, filing_status, reduction, divisor):
    start = reduction.start[filing_status]
    end = reduction.end[filing_status]
    full_exemption = (agi <= start) & (agi < end)
    partial_share = clip(round_((end - agi) / divisor, 2), 0, 1)
    return where(full_exemption, 1, partial_share)
