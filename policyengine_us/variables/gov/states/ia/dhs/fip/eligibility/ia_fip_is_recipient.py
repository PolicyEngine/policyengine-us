from policyengine_us.model_api import *


class ia_fip_is_recipient(Variable):
    value_type = bool
    entity = Person
    label = "Iowa FIP recipient status for the resource test"
    documentation = (
        "Whether the person qualified as an Iowa FIP recipient in the month under "
        "the resource rule. Include recipients whose grant was withheld under Iowa's "
        "minimum-payment or rounding rules and any other exceptions in effect for "
        "the month. Use the person's Iowa FIP status even if no payment was reported."
    )
    definition_period = MONTH
    reference = "https://www.legis.iowa.gov/docs/iac/rule/441.41.26.pdf#page=1"

    def formula(person, period, parameters):
        return person.filled_array(False)
