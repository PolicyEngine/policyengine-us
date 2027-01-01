from policyengine_us.model_api import *


class nm_property_tax_rebate_taxed_rent_share(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    default_value = 1
    unit = "/1"
    defined_for = StateCode.NM
    label = "Share of rent for homes subject to property tax for the New Mexico rebate"
    documentation = (
        "Enter the share of your annual rent, including any subsidy paid to "
        "the landlord, that was for homes subject to property tax. Enter it "
        "only if you lived in public housing, your building pays property tax "
        "(nm_public_housing_pays_property_tax is true), and you paid part of "
        "the year's rent for a home exempt from property tax. For example, "
        "if $2,500 of $8,000 was for a taxed home, enter 0.3125."
    )
    reference = (
        # NMSA 1978, Section 7-2-18, PDF pages 17-21.
        "https://www.nmlegis.gov/Sessions/03%20Regular/FinalVersions/HB0282.pdf#page=17",
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/0558a902-6362-47ca-8e3b-7cca3bc69b9d/2025%20PIT%20Packet_Final.pdf#page=83",
    )
