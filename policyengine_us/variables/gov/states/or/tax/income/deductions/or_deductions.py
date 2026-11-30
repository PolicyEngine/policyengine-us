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
        # 26 U.S.C. 63(b)(4) and 170(p).
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partI-sec63.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVI-sec170.htm",
        # P.L. 119-21, section 70424.
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/html/PLAW-119publ21.htm",
    )
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        itemizes_federally = tax_unit("tax_unit_itemizes", period)
        non_itemizer_charity = where(
            itemizes_federally,
            0,
            tax_unit("charitable_deduction_for_non_itemizers", period),
        )
        return max_(
            tax_unit("or_itemized_deductions", period),
            tax_unit("or_standard_deduction", period) + non_itemizer_charity,
        )
