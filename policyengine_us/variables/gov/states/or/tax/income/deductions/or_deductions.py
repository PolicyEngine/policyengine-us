from policyengine_us.model_api import *


class or_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "OR deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        # ORS 316.048 and 316.695(1).
        "https://www.oregonlegislature.gov/bills_laws/ors/ors316.html",
        "https://www.oregon.gov/dor/forms/FormsPubs/form-or-40_101-040_2021.pdf#page=3",
        # Subtraction code 363.
        "https://www.oregon.gov/dor/forms/FormsPubs/publication-or-17_101-431_2021.pdf#page=70",
        # Oregon standard deduction election and the married-separate rule.
        "https://www.oregon.gov/dor/forms/FormsPubs/publication-or-17_101-431_2021.pdf#page=95",
        # 26 U.S.C. 63(b)(4) and 170(p).
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partI-sec63.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVI-sec170.htm",
        # P.L. 119-21, section 70424.
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/html/PLAW-119publ21.htm",
    )
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        standard = tax_unit("or_standard_deduction", period)
        itemized = tax_unit("or_itemized_deductions", period)
        itemizes_federally = tax_unit("tax_unit_itemizes", period)
        charity = max_(0, tax_unit("charitable_deduction_for_non_itemizers", period))
        # Code 363 reduces the income on the standard-deduction path. OR-40
        # line 16 allows zero when the filer elects the standard deduction.
        # Compare the total reductions from income under those two elections.
        # Comparing the deduction lines alone (OR-17 p. 95) would choose
        # $2,500 itemized over a $2,350 standard deduction with $300 of code 363.
        standard_option = standard + where(
            ~itemizes_federally & (standard > 0), charity, 0
        )
        larger_deduction = max_(itemized, standard_option)

        filing_status = tax_unit("filing_status", period)
        separate = (filing_status == filing_status.possible_values.SEPARATE) & (
            tax_unit.household("state_code", period) == StateCode.OR
        )
        if not separate.any():
            return larger_deduction

        # OR-17 p. 95 bars the standard deduction when the spouse itemizes
        # in Oregon. When both separate Oregon returns are present, compare
        # the couple's combined deductions under each common election.
        person = tax_unit.members
        separate_head = person("is_tax_unit_head", period) & tax_unit.project(separate)
        marital_unit = person.marital_unit
        paired = separate_head & (marital_unit.nb_persons() == 2)
        paired = paired & (marital_unit.sum(separate_head) == 2)
        gain_from_itemizing = where(
            paired, tax_unit.project(itemized - standard_option), 0
        )
        standard_unavailable = paired & tax_unit.project(standard <= 0)
        pair_itemizes = (marital_unit.sum(gain_from_itemizing) > 0) | marital_unit.any(
            standard_unavailable
        )
        return where(
            tax_unit.any(paired),
            where(tax_unit.any(paired & pair_itemizes), itemized, standard_option),
            larger_deduction,
        )
