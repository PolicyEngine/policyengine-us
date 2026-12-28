from policyengine_us.model_api import *


class md_local_income_tax_before_credits(Variable):
    value_type = float
    entity = TaxUnit
    label = "MD local income tax before credits"
    unit = USD
    definition_period = YEAR
    defined_for = "md_must_file"
    reference = (
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=25",
        # § 10-809(1): an individual not required to file "is not liable for
        # income tax", which § 1-101(i)(2) says "includes the State income tax
        # and county income tax".
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-809&enactments=false",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=1-101&enactments=false",
    )
    adds = [
        "md_anne_arundel_county_tax",
        "md_frederick_county_tax",
        "md_montgomery_county_tax",
        "md_flat_rate_county_tax",
    ]
