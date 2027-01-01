from policyengine_us.model_api import *


class chip(Variable):
    value_type = float
    entity = Person
    label = "CHIP benefit outside family Medicaid months"
    unit = USD
    definition_period = YEAR
    reference = "https://www.macpac.gov/publication/chip-spending-by-state/"
    documentation = (
        "Net CHIP benefit for months outside part-year family Medicaid. This variable "
        "is gated by `chip_enrolled`, so it respects both eligibility and "
        "take-up. Use `chip_gross` for the eligibility-gated gross service "
        "value concept."
    )
    defined_for = "chip_enrolled"

    def formula(person, period, parameters):
        fraction = where(
            person("medicaid_part_year_family_coverage", period),
            person("medicaid_transitional_coverage_fraction", period),
            0,
        )
        return person("per_capita_chip", period) * (1 - fraction)
