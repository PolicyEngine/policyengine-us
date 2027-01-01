from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.chhs.wdp.eligibility.ca_wdp_passed_income_tests import (
    stored_ca_wdp_income_tests,
)


class ca_wdp_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "California 250 Percent Working Disabled Program income eligible"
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
        "Whether this person passes the California 250% Working Disabled "
        "Program net family income test. If both tests pass separately in a "
        "majority of months but not together, this test returns false. "
        "The model uses the "
        "applicant's income plus spouse income only when WDP spousal deeming "
        "applies or both spouses apply, and caps the FPL unit at the "
        "applicant plus spouse. What is left of the parents' income after "
        "SSI's allowances counts for an applicant under 18, unless a parent "
        "gets SSI/SSP or is in the program too. Impairment-related work "
        "expenses that are entered come off the earnings of the people who "
        "apply. For two spouses who both apply, this is the result of their "
        "joint application if it passes both income tests, and otherwise of "
        "this person's own. If the entries leave open which child an amount is "
        "for, whose child a person is, whether a person under 18 is in school "
        "or whether the person's own benefits are for a disability, and the "
        "answer depends on it, the test counts the spouse's whole income "
        "instead, and none of the parents'. The same holds if the property is "
        "above the limit of worksheet MC 338 C for one person or two and within "
        "the limit of ca_wdp_asset_eligible. An open answer of one applicant "
        "counts for the whole tax unit, and for a spouse or a child's parent in "
        "another one."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/xml/CFR-2025-title42-vol4-sec435-926.xml",
        "https://www.dhcs.ca.gov/services/working-disabled-program/",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/MC20338.pdf#page=1",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/MC20338.pdf#page=2",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/MC2033820instr.pdf#page=2",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/c01-26.pdf#page=8",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/c01-26.pdf#page=10",
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/c00-16.pdf#page=13",
        "https://www.ecfr.gov/current/title-20/section-416.1161#p-416.1161(a)(10)",
        "https://www.ecfr.gov/current/title-20/section-416.1163",
        "https://www.ecfr.gov/current/title-20/section-416.976",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820102",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820210",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830420",
    )
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        passes_250_percent, _ = stored_ca_wdp_income_tests(person, period, parameters)
        return passes_250_percent
