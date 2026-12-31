from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income.ia_files_separately import (
    separate_exemption_credit,
)


class ia_income_tax_before_refundable_credits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa income tax before refundable credits"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/sites/default/files/2022-01/IA1040%2841-001%29.pdf",
        "https://revenue.iowa.gov/media/2650/download?inline#page=60",
        "https://revenue.iowa.gov/sites/default/files/2023-01/2022IA1040%2841001%29.pdf",
        "https://revenue.iowa.gov/media/2721/download?inline#page=60",
    )
    defined_for = StateCode.IA

    def formula(tax_unit, period, parameters):
        tax_before = tax_unit("ia_income_tax_before_credits", period)
        nonref_credits = tax_unit("ia_non_refundable_credits", period)
        p = parameters(period).gov.states.ia.tax.income
        if p.married_filing_separately_on_same_return.availability:
            eligible, usable = separate_exemption_credit(
                tax_unit, period, p.credits.exemption
            )
            separate = tax_unit("ia_files_separately", period)
            nominal = tax_unit("ia_exemption_credit", period)
            nonref_credits = where(
                eligible
                & separate
                & (nonref_credits == nominal)
                & (tax_before == tax_unit("ia_income_tax_indiv", period)),
                usable,
                nonref_credits,
            )
        is_tax_exempt = tax_unit("ia_is_tax_exempt", period)
        tax_after = ~is_tax_exempt * max_(0, tax_before - nonref_credits)
        tax_reduced = tax_unit("ia_reduced_tax", period)
        return min_(tax_after, tax_reduced)
