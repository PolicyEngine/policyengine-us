from policyengine_us.model_api import *


class ny_itemized_deductions_phase_out(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "New York itemized deductions pre-TCJA overall limitation on allowed deductions"
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/68",  # pre-TCJA IRC 68
        "https://www.nysenate.gov/legislation/laws/TAX/615",  # 615(a), (c)(1)
        "https://www.law.cornell.edu/regulations/new-york/20-NYCRR-115.2",  # (b)(2)
        # PDF pages 2, 18-19: lines 5-7, line 40 worksheet, line 41, Worksheet 2
        "https://www.tax.ny.gov/pdf/2025/inc/it196i_2025.pdf#page=2",
    )
    defined_for = "ny_itemized_deductions_phase_out_applies"
    documentation = """
    The part of the pre-TCJA federal "Pease" overall limitation on itemized
    deductions (26 U.S.C. 68 as it existed before Public Law 115-97, to which
    NY Tax Law 615 conforms) that falls on the deductions New York allows.
    ny_itemized_deductions_max minus this amount is IT-196 line 42 (line 40
    less line 41) plus the NY-only college tuition deduction.

    Line 40 worksheet. The limitation (worksheet line 9, P) is the LESSER OF:
      (a) 3% of federal AGI over the applicable amount (worksheet lines 5-8), or
      (b) 80% of the deductions that are subject to the limitation (lines 1-4).
    It applies to total itemized deductions, INCLUDING the state and local
    income taxes (or general sales taxes) on form line 5, which New York
    deducts without the federal SALT cap before line 41 subtracts them.

    Line 41 and Worksheet 2. Tax Law 615(c)(1) subtracts those taxes
    (subtraction adjustment A). When federal AGI exceeds the Table 1 amount,
    Worksheet 2 shrinks the subtraction by the share of deductions the
    limitation took: A x (1 - r), where r = P / (worksheet line 3), rounded to
    the fourth decimal place. 20 NYCRR 115.2(b)(2) requires the same pro rata
    reduction of the 615(c) modifications. So line 42 = line 40 - line 41 =
    (deductions other than A) - (P - A x r), and this variable returns
    P - A x r, floored at zero. Because r is rounded, P - A x r can fall a few
    cents below zero when almost nothing but A is limited; the floor then
    leaves line 42 a few cents below the form's.

    Mapping of the worksheet's line-total inputs to PolicyEngine variables
    (Form IT-196 line numbers in brackets):

    Worksheet line 1 (L1) = form lines 4, 9, 15, 19, 20, 28, 39, i.e. the total
    itemized deductions before the limitation. In PolicyEngine this is
    ny_itemized_deductions_max (which leaves out the income or sales taxes)
    minus the NY-only college tuition deduction (added after line 40), plus A.
    Of form line 39 ("other itemized deductions"), gambling losses (line 29)
    are ny_wagering_losses_deduction; the rest (estate tax on income in
    respect of a decedent, amortizable bond premium, federal disaster loss,
    etc.) is not modeled in PolicyEngine and is therefore treated as zero.

    A (form line 5, subtraction adjustment A) is the larger of state income
    tax withheld (state_withheld_income_tax) and state plus local general
    sales taxes, matching the federal Schedule A line 5a election. New York
    City and Yonkers income taxes are left out: they depend on New York
    taxable income or tax, which depend on this variable, so including them
    would be circular. For residents of those cities A is therefore
    understated, which moves the result toward applying the whole limitation
    to the other deductions. Subtraction adjustments B through F are not
    modeled.

    Worksheet line 2 (L2) = form lines 4, 14, 16a, 20, 29, 30, 37, i.e. the
    deductions NOT subject to the limitation (26 U.S.C. 68(c)):
      - line 4  medical/dental        -> ny_medical_expense_deduction
      - line 14 investment interest   -> investment_interest_expense_deduction
      - line 20 casualty/theft loss   -> ny_casualty_loss_deduction
      - line 29 gambling losses       -> ny_wagering_losses_deduction
      - lines 16a/30/37 (qualified contributions, income-producing-property
        casualty, federal disaster loss) are not separately modeled in
        PolicyEngine and are treated as zero.

    L3 = L1 - L2 (worksheet line 3) is therefore the income or sales taxes,
    mortgage interest, real estate taxes, charitable gifts, and 2%-floor
    miscellaneous deductions - exactly the 68(c) base subject to the
    limitation. Because allowed investment interest appears in both L1 (inside
    ny_interest_deduction) and L2, it cancels out of L3, as intended.
    """

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ny.tax.income.deductions.itemized.phase_out

        # Form line 5 (subtraction adjustment A): state and local income taxes
        # or general sales taxes, whichever is larger. New York City and
        # Yonkers income taxes are left out because they depend on New York
        # taxable income or tax, which depend on this variable.
        # The worksheet runs in float64: the result subtracts A x ratio from a
        # limitation that includes A, and A can be far larger than the result.
        income_taxes = tax_unit("state_withheld_income_tax", period)
        sales_taxes = add(tax_unit, period, ["state_sales_tax", "local_sales_tax"])
        income_or_sales_taxes = max_(income_taxes, sales_taxes).astype(np.float64)

        # Worksheet line 1 (L1): total itemized deductions before the
        # limitation, including the income or sales taxes on form line 5.
        # ny_itemized_deductions_max excludes those taxes and includes the
        # NY-only college tuition deduction, which is added after line 40.
        itemized_max = tax_unit("ny_itemized_deductions_max", period)
        college_tuition = tax_unit("ny_college_tuition_deduction", period)
        l1 = itemized_max - college_tuition + income_or_sales_taxes

        # Worksheet line 2 (L2): deductions not subject to the limitation
        # (26 U.S.C. 68(c)) - medical, investment interest, casualty/theft,
        # gambling losses.
        medical = tax_unit("ny_medical_expense_deduction", period)
        investment_interest = tax_unit("investment_interest_expense_deduction", period)
        casualty = tax_unit("ny_casualty_loss_deduction", period)
        wagering = tax_unit("ny_wagering_losses_deduction", period)
        l2 = medical + investment_interest + casualty + wagering

        # Worksheet line 3 (L3): deductions subject to the limitation. Floored at
        # zero to implement the worksheet's line-3 stop ("If line 2 is not less
        # than line 1, your deduction is not limited").
        l3 = max_(l1 - l2, 0)

        # Worksheet line 4 (L4): 80% of the limited deductions.
        l4 = l3 * p.deduction_limited_rate

        # Worksheet lines 5-8: 3% of federal AGI over the applicable amount.
        # The defined_for guard already restricts this to filers whose federal
        # AGI exceeds the applicable amount (worksheet line 7), so the excess is
        # positive; max_ guards the vectorized boundary.
        agi = tax_unit("ny_recomputed_federal_agi", period)
        filing_status = tax_unit("filing_status", period)
        applicable_amount = p.start[filing_status]
        agi_excess = max_(agi - applicable_amount, 0)
        l8 = agi_excess * p.agi_excess_rate

        # Worksheet line 9: the limitation is the smaller of the two limbs.
        limitation = min_(l4, l8)

        # Worksheet 2, line 3: the limitation over worksheet line 3, rounded
        # to the fourth decimal place (zero when nothing is limited).
        ratio = np.round(
            np.divide(
                limitation,
                l3,
                out=np.zeros_like(limitation),
                where=l3 > 0,
            ),
            4,
        )

        # Worksheet 2, lines 4-8: line 41 subtracts A x (1 - ratio), so the
        # A x ratio share of the limitation falls on the taxes New York
        # disallows. The rest stays on the deductions New York allows.
        return max_(limitation - income_or_sales_taxes * ratio, 0)
