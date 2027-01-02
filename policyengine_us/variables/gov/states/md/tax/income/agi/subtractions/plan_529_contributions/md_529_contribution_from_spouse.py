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
        "Otherwise the model estimates. If a spouse's own total is above "
        "the gifts listed for that spouse, the rest counts toward one more "
        "beneficiary. With a joint total and only one spouse's total, the "
        "balance belongs to the other spouse, but only if somebody lists a "
        "gift, nobody enters a count of beneficiaries and the balance covers "
        "the gifts listed for that other spouse. If none is listed for that "
        "spouse, the balance counts toward as many beneficiaries as the "
        "return lists. If the two spouses' totals add up to the joint "
        "total, the model works out each spouse's deduction separately. "
        "Otherwise it estimates one deduction from the joint total and any "
        "listed gifts or counts. A count of beneficiaries on either spouse "
        "replaces these estimates, but can give too much if one gift is "
        "above $2,500 and another is below."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText"
        "?article=gtg&section=10-208"
    )
