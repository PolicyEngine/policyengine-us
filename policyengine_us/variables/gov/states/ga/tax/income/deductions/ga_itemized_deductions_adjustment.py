from policyengine_us.model_api import *


class ga_itemized_deductions_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia itemized deductions adjustment"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.GA
    documentation = (
        "Georgia-specific reduction of federal itemized deductions (Form 500, "
        "Line 12b), such as investment interest expense for the production of "
        "income Georgia exempts, entered as a positive amount. Through 2023, "
        "O.C.G.A. § 48-7-27(b)(3) also removed income taxes paid to other "
        "jurisdictions. From 2024 it instead removes the section 164 deduction "
        "above $10,000 ($5,000 married filing separately), which ga_deductions "
        "computes, so leave other-state income taxes out of this input for "
        "2024 and later."
    )
    # An explicit input because the baseline microdata do not separately
    # observe components such as exempt-income investment interest.
    reference = (
        "https://www.legis.ga.gov/api/legislation/document/20212022/212122#page=9",
        "https://dor.georgia.gov/document/document/2025-it-511-individual-income-tax-booklet/download#page=16",
        "https://dor.georgia.gov/document/document/2026-it-511-individual-income-tax-booklet/download#page=17",
    )
