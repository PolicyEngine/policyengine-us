from policyengine_us.model_api import *
from policyengine_us.tools.section_911 import (
    LegacyExclusionInput,
    has_section_911_leaf_inputs,
    uprate_legacy_exclusion,
)


class foreign_earned_income_exclusion(LegacyExclusionInput, Variable):
    value_type = float
    entity = TaxUnit
    label = "Foreign earned income exclusion"
    unit = USD
    documentation = "Income earned and any housing expense in foreign countries that is excluded from adjusted gross income under 26 U.S. Code § 911. Other income inputs are the amounts left after the exclusion. Section 911(f) adds this amount back to set the tax rates on that income: line 2c of the Foreign Earned Income Tax Worksheet (Form 2555 lines 45 and 50, less deductions disallowed because they relate to the excluded income). Modified adjusted gross incomes add back section_911_excluded_income, the Form 2555 amounts before that subtraction. The net investment income tax adds back only the section 911(a)(1) part; see niit_magi_section_911_addition. When not entered directly, it is derived as Form 2555 line 43 minus line 44, plus line 50, minus worksheet line 2b, floored at zero. An entered legacy amount, including zero, overrides that calculation. Without supplied leaf inputs, the legacy default, carry-over, and uprating behavior are preserved."
    definition_period = YEAR
    reference = [
        "https://www.law.cornell.edu/uscode/text/26/911",
        "https://www.irs.gov/pub/irs-pdf/i1040gi.pdf#page=37",
    ]

    def formula(tax_unit, period, parameters):
        if not has_section_911_leaf_inputs(tax_unit, period):
            # A formula cannot also declare Core uprating. Preserve the
            # old dollar input's per-capita default uprating here instead,
            # including signed inputs and Core's held-flat index boundaries.
            # As Core does, uprate only from an entered input this branch
            # reads. A year this simulation calculated was itself uprated
            # and rounded to float32, so uprating from it would make the
            # result depend on which years were calculated first.
            holder = tax_unit.simulation.get_holder("foreign_earned_income_exclusion")
            return uprate_legacy_exclusion(holder, period)
        gross = tax_unit("foreign_earned_income_exclusion_gross", period)
        allocable_deductions = tax_unit(
            "foreign_earned_income_exclusion_allocable_deductions", period
        )
        housing_deduction = tax_unit("foreign_housing_deduction", period)
        disallowed_deductions = tax_unit(
            "foreign_earned_income_exclusion_disallowed_deductions", period
        )
        # Worksheet line 2c: if zero or less, enter zero. Other income and
        # deduction inputs retain their existing model definitions.
        return max_(
            0, gross - allocable_deductions + housing_deduction - disallowed_deductions
        )
