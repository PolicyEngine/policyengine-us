from policyengine_us.model_api import *


class ILBAPSupportShare(Enum):
    NOT_STATED = "Not stated"
    HALF_OR_LESS = "Half or less"
    MORE_THAN_HALF = "More than half"


class il_bap_support_share(Variable):
    value_type = Enum
    possible_values = ILBAPSupportShare
    default_value = ILBAPSupportShare.NOT_STATED
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.IL
    label = (
        "Share of support provided by the Illinois Benefit Access claimant and spouse"
    )
    documentation = (
        "Enter the share of this person's total financial support for the claim "
        "year provided by the claimant alone or together with their spouse. "
        "Half or less rules out counting this person as an additional resident. "
        "More than half alone does not establish residence or the other conditions. "
        "Leave blank to retain the estimate based on tax and household information."
    )
    reference = (
        "https://ilga.gov/legislation/ilcs/fulltext?DocName=032000250K3.05a",
        "https://ilaging.illinois.gov/benefitsaccess.html",
    )
