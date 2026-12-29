from policyengine_us.model_api import *


class tn_ecf_choices_worker_resources(Variable):
    value_type = float
    entity = Person
    label = "Tennessee ECF CHOICES worker countable resources"
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.TN
    default_value = -1
    unit = USD
    documentation = (
        "Enter the amount after any community spouse resource assessment, "
        "parental deeming and exclusions under rule 1200-13-20-.08(6)(d)6. "
        "For an unmarried adult the default is individual SSI resources. "
        "A negative value indicates that an assessment is still required."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.06",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.tn.tenncare.medicaid.ecf_choices.worker
        minor = person("monthly_age", period) < p.parent_deeming_age_limit
        married = person("is_ssi_married", period.this_year)
        return where(
            minor | married, -1, person("ssi_countable_resources", period.this_year)
        )
