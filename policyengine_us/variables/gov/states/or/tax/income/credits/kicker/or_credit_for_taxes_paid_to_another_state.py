from policyengine_us.model_api import *
from policyengine_us.tools.or_kicker import (
    OR_MISSING_REPORTED_THRESHOLD,
    REPORTED_OR_OTHER_STATE_CREDIT,
    read_or_tax_input,
)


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

    def formula(tax_unit, period, parameters):
        reported = read_or_tax_input(tax_unit, REPORTED_OR_OTHER_STATE_CREDIT, period)
        if reported is None:
            return 0
        return where(reported > OR_MISSING_REPORTED_THRESHOLD, reported, 0)
