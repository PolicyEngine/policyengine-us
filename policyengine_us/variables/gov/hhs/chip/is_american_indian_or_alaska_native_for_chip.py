from policyengine_us.model_api import *


class is_american_indian_or_alaska_native_for_chip(Variable):
    value_type = bool
    entity = Person
    label = "American Indian or Alaska Native under the CHIP cost-sharing rules"
    definition_period = YEAR
    documentation = (
        "The person is a member of a federally recognized Indian tribe, band "
        "or group, an Alaska Native enrolled under the Alaska Native Claims "
        "Settlement Act, or a person the Secretary of the Interior considers "
        "an Indian for any purpose. 42 CFR 457.535 bars CHIP cost sharing for "
        "these children in every state. Georgia's PeachCare for Kids and "
        "Iowa's Hawki use this input to exempt them from premiums. Texas "
        "waives the family enrollment fee under Texas Works Handbook D-1810."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-457.10",
        "https://www.ecfr.gov/current/title-42/section-457.535",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/d-1810-general-policy",
    )
