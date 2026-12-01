from policyengine_us.model_api import *


class form_4952_investment_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Form 4952 investment expenses"
    unit = USD
    definition_period = YEAR
    reference = [
        "https://www.irs.gov/pub/irs-prior/f4952--2009.pdf#page=4",
        "https://www.irs.gov/pub/irs-prior/f4952--2017.pdf#page=4",
        "https://www.irs.gov/pub/irs-prior/f4952--2025.pdf#page=4",
    ]
    documentation = """
    Form 4952 line 5 includes allowed non-interest deductions directly
    connected with investment income under section 163(d)(4)(C).
    Historically, miscellaneous investment expenses were limited to the
    smaller of the investment fees on Schedule A line 23 and the net
    miscellaneous deduction on line 27. After 2017, the miscellaneous
    deduction is suspended, while allowed nonmiscellaneous expenses still count.
    """

    def formula(tax_unit, period, parameters):
        allowed_expenses = max_(
            0,
            tax_unit_non_dep_add(
                tax_unit, period, ["allowed_non_miscellaneous_investment_expenses"]
            ),
        )
        if not parameters(period).gov.irs.deductions.itemized.misc.applies:
            return allowed_expenses
        fees = tax_unit_non_dep_add(tax_unit, period, ["investment_expenses"])
        # With no positive investment fees, the AGI floor cannot affect
        # line 5. Historical Schedule A can be calculated without AGI.
        if not np.any(fees > 0):
            return allowed_expenses
        line_27 = tax_unit("misc_deduction", period)
        # Use a supplied Schedule A line 27. A computed line 27 can include
        # dependent non-investment expenses from the shared miscellaneous pool.
        supplied_line_27 = tax_unit.simulation._get_recorded_input_array(
            "misc_deduction", period
        )
        if supplied_line_27 is None:
            p = parameters(period).gov.irs.deductions.itemized.misc
            filer_misc = tax_unit_non_dep_add(tax_unit, period, p.sources)
            filer_line_27 = max_(
                0, filer_misc - p.floor * tax_unit("positive_agi", period)
            )
            line_27 = min_(line_27, filer_line_27)
        return allowed_expenses + max_(0, min_(fees, line_27))
