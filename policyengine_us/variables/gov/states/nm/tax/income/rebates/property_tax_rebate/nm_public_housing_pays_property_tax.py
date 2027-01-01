from policyengine_us.model_api import *


class nm_public_housing_pays_property_tax(Variable):
    value_type = bool
    entity = Household
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.NM
    label = "New Mexico public housing building is subject to property tax"
    documentation = (
        "Enter true only if the household lives in public housing "
        "(is_in_public_housing) and the building was subject to property tax "
        "for the year. False keeps public housing rent excluded from the "
        "rebate from 2021 onward. If true, tenants who also paid rent for "
        "an untaxed home during the year should enter "
        "nm_property_tax_rebate_taxed_rent_share."
    )
    reference = (
        "https://www.nmlegis.gov/Sessions/03%20Regular/FinalVersions/HB0282.pdf#page=17",
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/0558a902-6362-47ca-8e3b-7cca3bc69b9d/2025%20PIT%20Packet_Final.pdf#page=83",
    )
