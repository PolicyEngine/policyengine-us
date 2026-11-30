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
        "on their own California return. Registered domestic partners file "
        "apart federally, so the federal status can be single, head of "
        "household, surviving spouse, or separate. The input has no effect on "
        "a joint federal return, which is modeled as a joint California "
        "return: the model holds the spouses' combined amounts, not those of "
        "a separate California return. The input also selects the separate "
        "filer's threshold for the itemized deduction limit."
    )
    reference = "https://www.ftb.ca.gov/forms/2025/2025-540-instructions.html"
