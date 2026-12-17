from policyengine_us.model_api import *


class az_ccap_quality_enhanced_provider(Variable):
    value_type = bool
    entity = Person
    label = "Arizona Child Care Assistance Program quality enhanced provider"
    documentation = "From October 2021, true for a Quality First three-, four- or five-star provider or a nationally accredited provider. Before October 2021, true for a nationally accredited provider: the quality premium then depended on the credential, and the multiplier gives the accredited rate."
    definition_period = MONTH
    defined_for = StateCode.AZ
    reference = (
        "https://des.az.gov/services/child-and-family/child-care/des-contracted-child-care-provider-resources",
        "https://des.az.gov/sites/default/files/dl/CCA-1227A.pdf",
    )
