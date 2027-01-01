from policyengine_us.model_api import *


class md_529_contribution_from_spouse(Variable):
    value_type = float
    entity = Person
    label = "Maryland 529 contributions for this beneficiary from the spouse"
    documentation = (
        "On a joint return, enter the annual amount the spouse contributed "
        "for this beneficiary across all eligible accounts. Report each "
        "beneficiary separately. These amounts break down the spouse's "
        "own 529 contribution. "
        "The result is exact if every gift of both spouses is listed. "
        "Otherwise the model estimates. Unlisted gifts of a spouse count "
        "toward one more beneficiary. With a joint total and only one "
        "spouse's total, the balance belongs to the other spouse, and "
        "without a list it counts toward as many beneficiaries as the "
        "return lists. A count of beneficiaries on either spouse replaces "
        "this estimate, but can give too much if one gift is above $2,500 "
        "and another is below."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText"
        "?article=gtg&section=10-208"
    )
