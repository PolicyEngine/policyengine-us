from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.chhs.wdp.eligibility.ca_wdp_passed_income_tests import (
    stored_ca_wdp_income_tests,
)


class ca_wdp_ssi_ssp_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "California 250 Percent Working Disabled Program SSI/SSP income eligible"
    definition_period = YEAR
    documentation = (
        "Both income tests must pass together in more than six months. "
        "Counting starts with the first payment. If a later month has pay, "
        "January is stored as zero and monthly entries leave more than $0.50 "
        "of annual wages unaccounted for, the rest goes to the one missing "
        "month. It goes to January if January itself or several months are "
        "missing or January was set in Python code after the household was "
        "built. Enter every month to settle this. "
        "Under 19, passing both tests carries through the rest of the year "
        "or through the month of the 19th birthday. "
        "Whether this person passes a first-pass SSI/SSP income screen for "
        "California's 250% Working Disabled Program after disregarding the "
        "worker's modeled earned income and modeled disability income. This "
        "approximates the program requirement that a person would be "
        "SSI/SSP-eligible if not for earned income. An ineligible spouse's "
        "earned and unearned income counts when WDP spousal deeming applies. "
        "What is left of the parents' income after SSI's allowances counts "
        "for an applicant under 18. An unmarried nonblind minor who is a dependent or lives "
        "with a linked parent "
        "has the level for a disabled minor, and a blind person of any age "
        "the one for the blind. For two spouses who both apply, this is the "
        "result of their joint application if it passes both income tests, "
        "and otherwise of this person's own. If the entries leave open which "
        "child an amount is for, whose child a person is, whether a person under "
        "18 is in school or whether the person's own benefits are for a "
        "disability, and the answer depends on it, the test counts only this "
        "person's own income instead. The same holds if the property is above "
        "the limit of worksheet MC 338 C for one person or two and within the "
        "limit of ca_wdp_asset_eligible. An open answer of one applicant counts "
        "for the whole tax unit, and for a spouse or a child's parent in another "
        "one."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/xml/CFR-2025-title42-vol4-sec435-926.xml",
        "https://www.dhcs.ca.gov/services/working-disabled-program/",
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/medi-cal/non-magi/250-percent-wdp.html",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/MC2033820A.pdf#page=1",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/c01-26.pdf#page=8",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/c01-26.pdf#page=10",
        "https://stgenssa.sccgov.org/debs/program_handbooks/medi-cal/assets/26250WDP/ElgCriteria.htm",
        "https://www.cdss.ca.gov/Portals/9/CAPI/CAPI_Regulations-Accessible.pdf#page=45",
        "https://cdss.ca.gov/Portals/13/SHD/ParaRegIndex/SSI%20Monthly%20Payment%20Amounts%202026.pdf",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830420",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320430",
    )
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        _, passes_ssi_ssp = stored_ca_wdp_income_tests(person, period, parameters)
        return passes_ssi_ssp
