from policyengine_us.model_api import *


class ca_medicaid_ltss_health_insurance_premiums(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    default_value = 0
    label = "California Medi-Cal LTSS health insurance premiums"
    documentation = (
        "Monthly health insurance premiums deducted from net nonexempt income "
        "before half-up rounding under 22 CCR §§ 50555.2 and 50653(a)(2)(C), "
        "distinct from ordinary incurred medical bills applied after rounding "
        "toward Share of Cost under 22 CCR § 50657."
    )
    reference = ("https://www.law.cornell.edu/regulations/california/22-CCR-50653",)

    def formula(person, period, parameters):
        return person.empty_array()
