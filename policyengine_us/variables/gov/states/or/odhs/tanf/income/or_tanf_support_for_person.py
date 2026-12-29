from policyengine_us.model_api import *


class or_tanf_support_for_person(Variable):
    value_type = float
    entity = Person
    label = "Current child support for this beneficiary for Oregon TANF"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Monthly allocation of child_support_received by beneficiary, including "
        "direct payments. If supplied for anyone in the SPM unit, enter the full "
        "allocation for the unit. Omitted people then receive zero. If all are "
        "unspecified (-1), payments belong to the reporting person unless "
        "only adults past the student age limit with unknown caretaker status "
        "and no full-time secondary enrollment report support for minors."
    )
    reference = "https://ch461rules.odhs.oregon.gov/rules/461-145-0080.pdf#page=1"
    defined_for = StateCode.OR
