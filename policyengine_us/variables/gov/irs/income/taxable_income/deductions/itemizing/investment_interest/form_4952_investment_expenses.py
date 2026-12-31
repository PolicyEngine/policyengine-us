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
            tax_unit_non_dep_add(tax_unit, period, ["investment_expenses"]),
        )
        p = parameters(period).gov.irs.deductions.itemized.misc
        if not p.applies:
            return allowed_expenses
        fees = min_(
            tax_unit_non_dep_add(tax_unit, period, ["investment_fees"]),
            tax_unit_non_dep_add(
                tax_unit, period, ["other_limited_miscellaneous_deductions"]
            ),
        )
        # With no positive investment fees, the AGI floor cannot affect
        # line 5. Historical Schedule A can be calculated without AGI.
        if not np.any(fees > 0):
            return allowed_expenses
        # Use a supplied Schedule A line 27. A computed line 27 can include
        # dependent non-investment expenses from the shared miscellaneous pool.
        supplied_line_27 = tax_unit.simulation._get_recorded_input_array(
            "misc_deduction", period
        )
        filer_misc = tax_unit_non_dep_add(tax_unit, period, p.sources)
        filer_line_27 = max_(0, filer_misc - p.floor * tax_unit("positive_agi", period))
        if supplied_line_27 is None:
            line_27 = min_(tax_unit("misc_deduction", period), filer_line_27)
        else:
            # Core fills omitted rows in a supplied array with zero. A
            # situation retains the distinction between omission and $0.
            situation = tax_unit.simulation.situation_input or {}
            units = situation.get("tax_units", {})
            line_27 = supplied_line_27
            if units:
                entered = []
                for unit in units.values():
                    value = unit.get("misc_deduction")
                    if isinstance(value, dict):
                        value = value.get(str(period), value.get(int(str(period))))
                    entered.append(value is not None)
                if any(entered):
                    mask = np.resize(entered, tax_unit.count)
                    line_27 = where(mask, supplied_line_27, filer_line_27)
        return allowed_expenses + max_(0, min_(fees, line_27))
