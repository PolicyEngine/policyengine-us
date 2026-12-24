from policyengine_us.model_api import *


class md_ccs_business_property_sale_proceeds(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Net business property-sale proceeds for Maryland CCS"
    documentation = (
        "Enter net proceeds from the business of selling property, including "
        "proceeds reported as capital gains. Enter each amount only once "
        "across this input and self_employment_income."
    )
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.02#B"
