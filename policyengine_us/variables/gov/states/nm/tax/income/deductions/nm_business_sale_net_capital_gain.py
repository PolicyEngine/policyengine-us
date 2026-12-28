from policyengine_us.model_api import *


class nm_business_sale_net_capital_gain(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Net capital gain from business sales allocated or apportioned to New Mexico"
    )
    unit = USD
    definition_period = YEAR
    documentation = (
        "Net capital gain from the sale of a business that is allocated or "
        "apportioned to New Mexico under NMSA 7-2-11. Enter the qualifying "
        "gain of this tax unit's head and spouse only, leaving out any "
        "dependent's gain, before the deduction cap. Include it "
        "in the reported capital gain amounts; it is not additional income. "
        "The deduction is limited by the total net capital gain on the "
        "return. Defaults to zero."
    )
    reference = (
        # NMSA 7-2-34(A)(2), as amended by 2024 HB252, section 8.
        "https://www.nmlegis.gov/Sessions/24%20Regular/final/HB0252.pdf#page=30",
        # 2025 PIT-ADJ instructions, line 16.
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/0558a902-6362-47ca-8e3b-7cca3bc69b9d/2025%20PIT%20Packet_Final.pdf#page=50",
    )
    defined_for = StateCode.NM
