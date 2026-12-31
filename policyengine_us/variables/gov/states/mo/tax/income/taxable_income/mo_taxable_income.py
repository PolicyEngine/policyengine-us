from policyengine_us.model_api import *


class mo_taxable_income(Variable):
    value_type = float
    entity = Person
    label = "Missouri AGI minus deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://dor.mo.gov/forms/MO-A_2021.pdf",
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2021.pdf#page=8",
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2022.pdf#page=8",
        # Line 7 note on negative income.
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2023.pdf#page=7",
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2024.pdf#page=8",
        "https://www.revisor.mo.gov/main/OneSection.aspx?section=143.111&bid=7201&hl=",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # calculate tax unit MO AGI: Form MO-1040 Line 6 adds columns 5Y and
        # 5S, either of which can be negative
        tax_unit = person.tax_unit
        mo_agi = person("mo_adjusted_gross_income", period)
        unit_mo_agi = tax_unit.sum(mo_agi)

        # calculate sum of all tax unit MO deductions
        #   2021 and 2022 Form MO-1040 instructions on page 8 say:
        #     If you claimed the standard deduction on your federal return,
        #     enter the standard deduction amount for your filing status.
        #     The amounts are listed on Form MO-1040, Line 14.
        #     If you itemized on your federal return, you may want to itemize
        #     on your Missouri return or take the standard deduction, whichever
        #     results in a higher deduction.
        federal_itemizer = tax_unit("tax_unit_itemizes", period)
        itmded = tax_unit("mo_itemized_deductions", period)
        stdded = tax_unit("standard_deduction", period)  # same as federal
        mo_deduction = where(federal_itemizer, max_(itmded, stdded), stdded)
        unit_mo_deductions = (
            mo_deduction
            + tax_unit("mo_federal_income_tax_deduction", period)
            + tax_unit("mo_pension_and_ss_or_ssd_deduction", period)
            + tax_unit("mo_head_of_household_exemption", period)
            + tax_unit("mo_long_term_care_insurance_deduction", period)
            + tax_unit("mo_military_income_deduction", period)
        )
        # Note: There would also be personal and/or dependent exemptions
        # as part of this formula, but they are legally based on eligibility
        # for the federal versions of those exemptions, both of which are
        # suspended through 2025 federally. The HoH/QW additional exemption
        # on Line 15 is a separate Missouri provision and is included above.

        # calculate taxable income for tax unit
        unit_taxinc = max_(0, unit_mo_agi - unit_mo_deductions)

        # Allocate taxable income using Line 7 shares. Under the 2023
        # instructions (page 7), a spouse with negative income uses zero
        # percent and the spouse with positive income uses 100 percent.
        # Use a mask to avoid dividing by zero; default shares remain zero.
        # RSMo 143.031.2 sets each share as the exact proportion of Missouri
        # AGI, so the shares are not rounded to whole percents (candidate
        # us-mo:combined-return-income-percentage-rounding).
        positive_mo_agi = max_(0, mo_agi)
        unit_positive_mo_agi = tax_unit.sum(positive_mo_agi)
        ind_agi_share = np.zeros_like(unit_positive_mo_agi)
        mask = unit_positive_mo_agi > 0
        ind_agi_share[mask] = positive_mo_agi[mask] / unit_positive_mo_agi[mask]

        return ind_agi_share * unit_taxinc
