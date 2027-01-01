from policyengine_us.model_api import *


class ca_ala_general_assistance_unable_to_work(Variable):
    value_type = bool
    entity = Person
    label = "Unable to work this month for Alameda County General Assistance"
    definition_period = MONTH
    documentation = (
        "Enter true when a physical or mental disability prevents work this month. "
        "An illness or injury lasting less than one calendar month does not count "
        "under sections 9-2-4.31 and 9-2-4.311."
    )
    reference = "https://socialservices.alamedacountyca.gov/acssa-assets/PDF/GA-Policies/GA-Regulations.pdf#page=17"

    def formula(person, period, parameters):
        # A monthly entry does not establish disability in a later month.
        return False
