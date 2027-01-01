from policyengine_us.model_api import *


class md_tca_support_for_self(Variable):
    value_type = bool
    entity = Person
    label = "Maryland TCA child support is for the SSI recipient personally"
    documentation = "True identifies the recipient as the beneficiary. False or omitted retains the usual household attribution."
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = "https://dsd.maryland.gov/regulations/Pages/07.03.03.06.aspx"
