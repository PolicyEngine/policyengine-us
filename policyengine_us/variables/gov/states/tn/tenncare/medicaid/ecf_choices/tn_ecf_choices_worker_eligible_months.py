from policyengine_us.model_api import *


class tn_ecf_choices_worker_eligible_months(Variable):
    value_type = int
    entity = Person
    label = "Months eligible for Tennessee's ECF CHOICES Working Disabled Group"
    definition_period = YEAR
    defined_for = StateCode.TN
    unit = "month"
    reference = "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08"

    def formula_2026(person, period, parameters):
        if not person("receives_medicaid_long_term_care_services", period).any():
            return 0
        # ADD counts the months. A plain yearly read returns December alone.
        return person("tn_ecf_choices_worker_eligible", period, options=[ADD])
