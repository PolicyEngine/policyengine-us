from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.tax.income.deductions._id_non_itemizer_charity import (
    id_non_itemizer_charitable_deduction,
)
from policyengine_us.variables.gov.states.id.tax.income.subtractions.id_long_term_care_premiums_subtraction import (
    long_term_care_amounts,
)


class id_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Tax unit itemizes deductions for Idaho"
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3022/",  # (j)
        "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3022P/",
        # PDF pages 10, 48-49 (Form 40 election and Form 39R premiums).
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=10",
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_11-15-2021.pdf#page=10",
        "https://tax.idaho.gov/pressrelease/idaho-taxpayers-can-claim-some-2021-charitable-contributions-without-itemizing/",
    )
    documentation = (
        "Choose the larger combined Idaho deduction and premium "
        "subtractions. Itemization removes health and long-term care premiums included "
        "in the medical deduction; the standard election preserves them. "
        "Ties retain the standard deduction, unless itemization is required."
    )

    def formula(tax_unit, period, parameters):
        overlap = tax_unit("id_health_insurance_premiums_itemized_overlap", period)
        _, care_overlap = long_term_care_amounts(tax_unit, period, parameters)
        itemized = tax_unit("id_itemized_deductions", period)
        standard = tax_unit(
            "standard_deduction", period
        ) + id_non_itemizer_charitable_deduction(tax_unit, period, parameters)
        mandatory = tax_unit("separate_filer_itemizes", period)
        return mandatory | (itemized > standard + overlap + care_overlap)
