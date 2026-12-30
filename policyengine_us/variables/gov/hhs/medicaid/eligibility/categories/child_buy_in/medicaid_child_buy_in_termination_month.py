from policyengine_us.model_api import *


class medicaid_child_buy_in_termination_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "First month without child Medicaid buy-in coverage after early termination"
    documentation = (
        "Enter the first uncovered month after loss of state residence, death, "
        "voluntary termination, or an agency finding of erroneous eligibility "
        "due to agency error, fraud, abuse or perjury. Zero means no early end. "
        "Do not enter income changes or unpaid premiums. Age is tested separately."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.926",
        # PDF pages 4-5
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho25001.pdf#page=4",
    )

    def formula(person, period, parameters):
        return 0
