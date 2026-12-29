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
        "At least one qualifying service month establishes the annual waiver "
        "category. Only those months count toward costs under this category."
    )
    reference = (
        # PDF pages 50-51
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/tn-tenncare-iii-1115-overlay-09252026.pdf#page=50"
    )

    def formula_2026(person, period, parameters):
        return person("tn_ecf_choices_worker_eligible_months", period) > 0
