from policyengine_us.model_api import *
from policyengine_us.tools.annual_reported_input import calculate_annual_reported_input


class railroad_benefit_repayments(Variable):
    value_type = float
    entity = Person
    label = "Railroad Retirement Board benefit repayments"
    unit = USD
    definition_period = YEAR
    documentation = """
    Repayments of gross benefits reported in railroad_benefits, from Form
    RRB-1099 box 4 and Form RRB-1099-R box 8. Idaho uses these repayments to
    calculate the net Railroad Retirement benefits for Form 39R line 8b.
    Report the repayments for the tax year in which they were made.
    """
    reference = (
        "https://www.irs.gov/pub/irs-prior/p915--2025.pdf#page=5",
        "https://www.irs.gov/pub/irs-prior/p575--2025.pdf#page=8",
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=45",
    )
    calculate_output = calculate_annual_reported_input
