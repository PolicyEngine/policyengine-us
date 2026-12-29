from policyengine_us.model_api import *


class id_iccp_outside_family(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    default_value = False
    label = "Outside the Idaho Child Care Program family"
    documentation = (
        "Enter yes for an SPM unit member outside the family under IDAPA "
        "16.06.12.104, such as a partner with no child in common, a grown "
        "child who is not a dependent, another relative or a friend. Do not "
        "enter yes for the child's other parent or a parent without lawful "
        "status. No means no information was supplied. A yes is unnecessary "
        "when parent IDs for every child at home already show that this "
        "person is outside the family."
    )
    reference = "https://adminrules.idaho.gov/rules/current/16/160612.pdf"
