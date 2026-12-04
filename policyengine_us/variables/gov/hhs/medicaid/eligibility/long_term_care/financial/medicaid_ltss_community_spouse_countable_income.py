from policyengine_us.model_api import *


class medicaid_ltss_community_spouse_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS community spouse countable monthly income"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Monthly countable community income of the applicant's spouse "
        "when a community-property state permits a married institutional "
        "applicant who fails federal name-on-the-check initial income "
        "budgeting to elect the community-property method. Under IDAPA "
        "16.03.05.763-.766 (Idaho), a married long-term care applicant "
        "budgeted as an individual (whether with a community spouse or "
        "with a spouse institutionalized elsewhere) who is not "
        "income-eligible under federal attribution may choose the "
        "community-property method for initial income eligibility "
        "(federal spousal-impoverishment resource attribution under "
        "42 USC 1396r-5(c) bars community-property resource splitting for "
        "FSI couples with a community spouse and 42 USC 1396r-5(b)(2) "
        "governs post-eligibility patient liability; for non-FSI married "
        "couples where both spouses are institutionalized and elect "
        "community property under IDAPA 16.03.05.761-.764, community-"
        "property attribution also applies to resources, so callers must "
        "supply each spouse's total countable resources in "
        "medicaid_ltss_individual_countable_resources, supply any "
        "substantiated legally separate resources in "
        "medicaid_ltss_applicant_separate_resources (so separate property "
        "is preserved unsplit while community resources are split 50/50), "
        "and set id_medicaid_ltss_elects_community_property_method=True on "
        "the marital unit when forcing a tie-break election so both spouses' "
        "income and resources are evaluated under the community-property "
        "method), receiving an "
        "equal one-half share of the couple's combined community income "
        "before applying any valid Miller Trust exclusion (IDAPA "
        "16.03.05.872.02) and testing against the 300% SSI special income "
        "limit. Separate income of either spouse is not split under IDAPA "
        "16.03.05.764 and must be excluded from this community-income "
        "input. Defaults to -1 (not supplied, failing closed to federal "
        "name-on-the-check attribution, except that when both spouses in "
        "an Idaho two-spouse institutional marital unit share a CP "
        "election under IDAPA 16.03.05.761, a spouse who omits this input "
        "still inherits the shared CP budget with their spouse's "
        "community income inferred from the marital unit); supply 0 "
        "explicitly when the spouse has zero countable community income."
    )
    reference = (
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=56",
        "https://healthandwelfare.idaho.gov/services-programs/assisted-care-and-facilities/nursing-home-coverage",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month disclosure from carrying into later months.
        return -1
