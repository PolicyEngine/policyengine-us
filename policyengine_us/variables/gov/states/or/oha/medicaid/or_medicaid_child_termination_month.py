from policyengine_us.model_api import *


class or_medicaid_child_termination_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "First month without Oregon continuous child Medicaid after termination"
    documentation = (
        "Enter the first unprotected month for loss of residence, death, "
        "voluntary closure or an agency finding of erroneous eligibility. "
        "Zero means no termination. Do not report higher income here."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/oregon/Or-Admin-Code-SS-410-200-0135"
    )

    def formula(person, period, parameters):
        return 0
