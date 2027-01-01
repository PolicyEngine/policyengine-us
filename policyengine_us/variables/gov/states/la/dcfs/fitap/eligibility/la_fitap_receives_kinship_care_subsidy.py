from policyengine_us.model_api import *


class la_fitap_receives_kinship_care_subsidy(Variable):
    value_type = bool
    entity = Person
    label = "Louisiana Kinship Care Subsidy Program pays for this child"
    documentation = (
        "Whether Louisiana's Kinship Care Subsidy Program (KCSP) pays a subsidy "
        "for this child in the month. Enter it on the child. For foster care "
        "use is_in_foster_care."
    )
    definition_period = MONTH
    default_value = False
    reference = "https://public.powerdms.com/LADCFS/documents/398424"
