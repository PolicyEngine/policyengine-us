from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.earned_income.eitc_earned_income import (
    earned_income_before_medicaid_waiver_exclusion,
)


def own_earned_income(tax_unit, period):
    """The return's own federal earned income, as in eitc_earned_income before
    its floor at zero. An entry of eitc_earned_income does not change it."""
    return (
        earned_income_before_medicaid_waiver_exclusion(tax_unit, period)
        - tax_unit_non_dep_sum("inmate_pay", tax_unit, period)
        - tax_unit_non_dep_sum(
            "eitc_excluded_medicaid_waiver_payments", tax_unit, period
        )
    )


def ny_earned_income_with_addition(tax_unit, period):
    """
    The 2021 New York child credit uses this calculation alone. The state
    and city earned income credits first check the federal election and
    use this calculation when the federal comparison selects no election.

    Form IT-215-I (Worksheet A, line 3) and Form IT-213-I (Worksheet C, line
    4a, and line 2 of the Line 11 worksheet) add A-022, the dependent care
    benefits above the pre-ARPA limit, to 2021 earnings. The addition comes
    before the floor at zero, so a business loss can use it up.

    Elected 2019 earnings get no addition. That choice exists only if 2021
    earnings are lower, so an entered amount counts as 2019 earnings only if it
    is more than a dollar above the return's own 2021 earnings. This dollar
    margin is a model assumption, not part of the instructions. Smaller
    entries count as 2021 earnings. Zero counts as left out: an entry in one family
    sets the others in the same run to zero.

    Tax units without the addition keep their federal earned income.
    """
    federal = tax_unit("eitc_earned_income", period)
    addition = tax_unit("ny_dependent_care_addback", period)
    own = own_earned_income(tax_unit, period)
    elected = np.zeros(tax_unit.count, dtype=bool)
    if has_input_for_period(tax_unit.simulation, "eitc_earned_income", period):
        elected = federal > max_(own, 0) + 1
        own = where(federal > 0, min_(own, federal), own)
    earnings = where(elected, federal, max_(0, own + addition))
    return where(addition > 0, earnings, federal)


def get_ny_recomputed_branch(tax_unit, period, keep_reported_tax_and_eitc=False):
    """
    The branch whose federal adjusted gross income is New York's recomputed
    federal AGI (Form IT-201 line 19a), or None when the two are equal for
    every tax unit.

    New York matches federal credits computed with line 19a (the IT-213 and
    IT-215 recomputations). Line 19a is federal AGI as reported plus the Form
    IT-558 additions, including the 2020 charitable deduction for
    non-itemizers and the 2021 dependent care adjustment. Nothing else on the federal
    return is recomputed, so the branch sets adjusted gross income to line
    19a and keeps each unit's federal itemization choice. The deduction is
    zero in the branch, which already counts it in adjusted gross income.

    With ``keep_reported_tax_and_eitc``, for the Empire State child credit,
    the branch also keeps income tax before credits (Form 1040 line 18,
    which IT-213 Worksheet A takes as reported) and the federal earned income
    credit (which Schedule 8812 lines 12-13, carried by IT-213 Worksheet C
    line 7, take as reported). Its earned income includes the 2021 addition
    for dependent care benefits. The New York and New York City EITC branch
    does not read the tax: New York City income tax enters the federal
    deduction for state and local taxes.
    """
    deduction = tax_unit("charitable_contributions_ald", period)
    has_addition = tax_unit("ny_dependent_care_addback", period).any()
    if not deduction.any() and not has_addition:
        return None
    overrides = {
        "adjusted_gross_income": tax_unit("ny_recomputed_federal_agi", period),
        "charitable_contributions_ald": np.zeros(tax_unit.count),
        "tax_unit_itemizes": tax_unit("tax_unit_itemizes", period),
    }
    name = "ny_recomputed_federal_agi"
    if keep_reported_tax_and_eitc:
        if has_addition:
            overrides["eitc_earned_income"] = ny_earned_income_with_addition(
                tax_unit, period
            )
        overrides["income_tax_before_credits"] = tax_unit(
            "income_tax_before_credits", period
        )
        overrides["eitc"] = tax_unit("eitc", period)
        name = "ny_recomputed_federal_agi_for_child_credit"
    return get_override_branch(tax_unit.simulation, name, period, overrides)


class ny_recomputed_federal_agi(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York recomputed federal adjusted gross income"
    unit = USD
    documentation = (
        "Federal adjusted gross income as reported, plus the Form IT-558 "
        "addition adjustments and less its subtraction adjustments (Form "
        "IT-201 line 19a). New York AGI, the credits and the itemized "
        "deduction floors and limitation start from it. The additions are "
        "A-003 (2020 charitable deduction for non-itemizers) and A-022 "
        "(2021 dependent care exclusion above the pre-ARPA limit)."
    )
    definition_period = YEAR
    reference = (
        # 2020 IT-201 instructions, line 19a worksheet.
        "https://www.tax.ny.gov/pdf/2020/inc/it201i_2020.pdf#page=16",
        # 2020 IT-558 instructions, addition A-003.
        "https://www.tax.ny.gov/pdf/2020/inc/it558i_2020.pdf#page=2",
        "https://www.tax.ny.gov/pdf/2021/inc/it558i_2021.pdf#page=3",  # A-022
    )
    # Not limited to New York: its readers are, and New York City residents
    # are New York residents.

    adds = [
        "adjusted_gross_income",
        "charitable_contributions_ald",
        "ny_dependent_care_addback",
    ]
