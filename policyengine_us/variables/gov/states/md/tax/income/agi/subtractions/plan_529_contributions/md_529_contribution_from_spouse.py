from policyengine_us.model_api import *


class md_529_contribution_from_spouse(Variable):
    value_type = float
    entity = Person
    label = "Maryland 529 contributions for this beneficiary from the spouse"
    documentation = (
        "On a joint return, enter the annual amount the spouse contributed "
        "for this beneficiary across all eligible accounts. Report each "
        "beneficiary separately. These amounts break down the spouse's "
        "own 529 contribution. Unlisted gifts count toward one more "
        "beneficiary unless you enter a count."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText"
        "?article=gtg&section=10-208"
    )
