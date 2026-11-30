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
        "on their own California return. The federal return can have any "
        "filing status: registered domestic partners file apart federally, "
        "and some spouses who file jointly federally may file separate "
        "California returns. The input also selects the separate filer's "
        "threshold for the itemized deduction limit."
    )
    reference = "https://www.ftb.ca.gov/forms/2025/2025-540-instructions.html"
