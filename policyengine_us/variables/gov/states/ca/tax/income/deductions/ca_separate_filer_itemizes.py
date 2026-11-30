from policyengine_us.model_api import *


class ca_separate_filer_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    label = (
        "Spouse or registered domestic partner itemizes on a separate California return"
    )
    defined_for = StateCode.CA
    definition_period = YEAR
    documentation = (
        "Set this for a filer whose California return is married/RDP filing "
        "separately and whose spouse or registered domestic partner itemizes "
        "on their own California return. Registered domestic partners can do "
        "so while each files as single federally."
    )
    reference = "https://www.ftb.ca.gov/forms/2025/2025-540-instructions.html"
