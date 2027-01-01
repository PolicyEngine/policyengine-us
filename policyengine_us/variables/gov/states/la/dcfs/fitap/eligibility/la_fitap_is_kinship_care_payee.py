from policyengine_us.model_api import *


class la_fitap_is_kinship_care_payee(Variable):
    value_type = bool
    entity = Person
    label = "Payee for Louisiana's Kinship Care Subsidy Program"
    documentation = (
        "Whether Louisiana's Kinship Care Subsidy Program (KCSP) pays this adult the "
        "subsidy for a child in the home. Enter it if more than one adult lives "
        "there. Without an entry the only adult in the home is the payee."
    )
    definition_period = MONTH
    default_value = False
    reference = "https://public.powerdms.com/LADCFS/documents/398402"
