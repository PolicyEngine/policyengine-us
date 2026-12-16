from policyengine_us.model_api import *


class wi_medicaid_child_denied_due_to_employer_coverage(Variable):
    entity = Person
    value_type = bool
    label = (
        "Wisconsin child denied BadgerCare Plus solely for current employer coverage"
    )
    definition_period = MONTH
    reference = "https://www.emhandbooks.wisconsin.gov/bcplus/policyfiles/3/17/17.1.htm"
    defined_for = StateCode.WI

    def formula(person, period, parameters):
        return False
