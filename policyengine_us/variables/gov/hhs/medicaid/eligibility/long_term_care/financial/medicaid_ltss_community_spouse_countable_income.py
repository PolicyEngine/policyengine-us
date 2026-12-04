from policyengine_us.model_api import *


class medicaid_ltss_community_spouse_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS community spouse countable monthly income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly countable community income of the applicant's community "
        "spouse when a community-property state permits a married "
        "institutional applicant who fails federal name-on-the-check "
        "initial income budgeting to elect the community-property method. "
        "Under IDAPA 16.03.05.763-.764 (Idaho), a married long-term care "
        "applicant using the FSI method who is not income-eligible under "
        "federal attribution may choose the community-property method for "
        "initial income eligibility only (not for resource eligibility or "
        "post-eligibility patient liability, where 42 USC 1396r-5(b)(2) "
        "governs), receiving an equal one-half share of the couple's "
        "combined community income before testing against the 300% SSI "
        "special income limit. Separate income of either spouse is not "
        "split under IDAPA 16.03.05.764 and must be excluded from this "
        "community-income input. Defaults to zero."
    )
    reference = (
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=56",
        "https://healthandwelfare.idaho.gov/services-programs/assisted-care-and-facilities/nursing-home-coverage",
    )
