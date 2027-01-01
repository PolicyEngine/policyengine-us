from policyengine_us.model_api import *


class wa_pte_reported_combined_disposable_income(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    label = "Reported Washington property tax combined disposable income for the preceding assessment year"
    definition_period = YEAR
    documentation = (
        "Enter the assessment year's combined disposable income for the claimant, "
        "spouse or domestic partner and occupying co-owners after deductions. "
        "Enter 0 for zero income. The model reserves negative zero for missing reports. "
        "The bill estimate uses it in place of the collection year's income. "
        "Enter it for every collection year. An amount entered for an earlier "
        "year is not a report for a later one, and the model never raises it. "
        "The amount is held in single precision, so a small enough fraction of a "
        "cent can disappear: $60,000.001 is stored as $60,000. Larger fractions "
        "survive."
    )
    default_value = -0.0
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=458-16A-120",  # (3)
        "https://dor.wa.gov/sites/default/files/2022-02/64-0002.pdf#page=2",  # Part 5
    )
