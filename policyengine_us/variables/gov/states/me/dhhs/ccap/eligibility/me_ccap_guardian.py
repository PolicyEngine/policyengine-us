from policyengine_us.model_api import *


class MECCAPGuardian(Enum):
    UNKNOWN = "Unknown"
    YES = "Responsible guardian"
    NO = "Not a guardian"


class me_ccap_guardian(Variable):
    value_type = Enum
    possible_values = MECCAPGuardian
    default_value = MECCAPGuardian.UNKNOWN
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.ME
    label = "Guardian responsible for a child-only Maine CCAP family"
    documentation = (
        "Enter YES for every responsible adult, including guardians filing "
        "separately. Without a YES the child's tax-unit carers are tested. "
        "Use me_ccap_outside_family to document the family chart exclusion."
    )
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/inline-files/CCSP%20Rules%2011.26.19.pdf#page=15"
