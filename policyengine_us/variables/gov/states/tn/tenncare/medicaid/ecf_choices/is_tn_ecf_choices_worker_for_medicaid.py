from policyengine_us.model_api import *


class is_tn_ecf_choices_worker_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = (
        "Eligible for Medicaid through Tennessee's ECF CHOICES Working Disabled Group"
    )
    definition_period = YEAR
    defined_for = StateCode.TN
    documentation = (
        "Qualifying service months give the yearly waiver category only when, "
        "with any reported family Medicaid months, they fill the year. Fewer "
        "months count through medicaid_part_year_coverage_fraction."
    )
    reference = (
        # PDF pages 50-51
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/tn-tenncare-iii-1115-overlay-09252026.pdf#page=50"
    )

    def formula_2026(person, period, parameters):
        months = person("tn_ecf_choices_worker_eligible_months", period)
        covered = person("medicaid_part_year_coverage_fraction", period)
        return (months > 0) & (covered == 1)
