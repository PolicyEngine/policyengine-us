from policyengine_us.model_api import *


class wi_married_head_of_household(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Wisconsin head of household filer who is married"
    documentation = (
        "A head of household filer whose legal marital status for the "
        "Wisconsin return (wi_school_property_tax_credit_marital_status) is "
        "married. Wisconsin applies its married-filing-separately limits to "
        "these filers. An unknown marital status counts as unmarried."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        "https://www.revenue.wi.gov/TaxForms2025/2025-Form1-Inst.pdf#page=18",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleCS-Inst.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        filing_status = tax_unit("filing_status", period)
        head_of_household = (
            filing_status == filing_status.possible_values.HEAD_OF_HOUSEHOLD
        )
        marital_status = tax_unit(
            "wi_school_property_tax_credit_marital_status", period
        )
        married = marital_status == marital_status.possible_values.MARRIED
        return head_of_household & married
