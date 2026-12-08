from policyengine_us.model_api import *


class dc_gac_other_countable_resources(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    quantity_type = STOCK
    label = "Other countable resources owned by a DC GAC assistance unit member"
    documentation = (
        "Enter available cash on hand and other nonexempt resources beyond "
        "bank accounts, stocks, and bonds. Enter property at its countable "
        "equity after secured debts and applicable exemptions. When a "
        "nonmember co-owns a resource, divide its value equally among "
        "co-owners and enter each member's available share in the applicable "
        "resource input. Enter each resource only once."
    )
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-217.05#(a)(3)",
        "https://www.ecfr.gov/current/title-7/section-273.8#p-273.8(c)",
    )
