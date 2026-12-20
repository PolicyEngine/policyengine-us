from policyengine_us.model_api import *


class or_credit_for_taxes_paid_to_another_state(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oregon credit claimed for income taxes paid to another state"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Enter the Oregon credit claimed on the return for this tax year "
        "under Schedule OR-ASC or OR-ASC-NP code 802 or 815. This input "
        "currently feeds only the prior-year Oregon kicker tax base "
        "(or_tax_before_credits_in_prior_year) by subtracting it from "
        "supplied Oregon pre-credit tax for the same year; it is not "
        "subtracted from same-year Oregon income tax before refundable "
        "credits."
    )
    reference = "https://www.oregon.gov/dor/forms/FormsPubs/form-or-40-inst_101-040-1_2025.pdf#page=20"
