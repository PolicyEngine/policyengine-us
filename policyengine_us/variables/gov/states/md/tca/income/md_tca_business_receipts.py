from policyengine_us.model_api import *


class md_tca_business_receipts(Variable):
    value_type = float
    entity = Person
    label = "Annual gross business receipts for Maryland TCA"
    documentation = "Enter zero for no receipts. The default of -1 uses nonnegative net profit as a proxy."
    unit = USD
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.MD
    reference = "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0902%20TCA%20Earned%20Income%20rev%2011.22.doc"
