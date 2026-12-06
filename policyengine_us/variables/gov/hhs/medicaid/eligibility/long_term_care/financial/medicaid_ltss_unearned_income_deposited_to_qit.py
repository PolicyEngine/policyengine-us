from policyengine_us.model_api import *


class medicaid_ltss_unearned_income_deposited_to_qit(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS unearned income deposited to a qualified income trust"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Outside Oregon, report only non-exempt unearned income deposited to a "
        "qualified income trust (excluding already-exempt receipts such as "
        "exempt interest and dividends in Texas (MEPD E-3331.1 and E-3331.2) "
        "or Florida (65A-1.713(2)(e)), long-term care insurance benefits in "
        "Colorado (10 CCR 2505-10 § 8.100.7.C.3), and VA Aid and Attendance "
        "in Ohio, Alabama, Georgia, Indiana, or Idaho), or report any "
        "already-exempt portion in "
        "medicaid_ltss_exempt_unearned_income_deposited_to_qit so it is not "
        "deducted twice. In Georgia (GA DHS § 2407), callers must ensure "
        "supplied deposits satisfy Georgia's full-dollar minimum overage "
        "rule (at least $1 at exact cap $2,982), prohibition on direct-"
        "from-source deposits, and application/ongoing deadlines. In "
        "Oregon, because OAR 461-145-0540(9)(c) and ODHS "
        "IM-26-010 require depositing all monthly income when an Income Cap "
        "Trust is required, report actual gross monthly unearned deposits "
        "(including exempt bank/security investment income deposited into the "
        "trust) and also report the exempt overlap in "
        "medicaid_ltss_exempt_unearned_income_deposited_to_qit so it is not "
        "deducted twice. In South Dakota (ARSD 67:46:05:33.01) and Alaska "
        "(AS 47.07.020(f) and 7 AAC 100.606(a),(c) — following statute-first "
        "AS 47.07.020(f) so qualifying deposits made either by assignment "
        "or by the applicant after receipt are excluded; see "
        "us-ak:medicaid-ltss-qit-post-receipt-deposit), report actual gross "
        "monthly trust deposits "
        "here and report any countable monthly trust distributions paid to "
        "the beneficiary or countable third-party vendors separately in "
        "medicaid_ltss_qit_countable_distributions (including months in which "
        "countable distributions exceed the month's deposit or occur with $0 "
        "deposited); similarly, in Arizona (A.R.S. § 36-2934.01(D)), report "
        "countable Income-Only Trust disbursements in "
        "az_medicaid_ltss_income_only_trust_countable_distributions. In "
        "Mississippi (23 Miss. Admin. Code Pt. 103, R. 5.17(C)(4)), a "
        "nursing-facility or ICF/IID resident with a valid Income Trust who "
        "pays income directly to the facility ($0 or partial trust funding) "
        "should also set ms_medicaid_ltss_has_valid_income_trust=True. In "
        "Arkansas and Oklahoma, callers must supply deposits only for income "
        "trusts whose remainder-payback clause reimburses the state up to the "
        "remaining balance in the trust for total medical assistance paid on "
        "the beneficiary's behalf per 42 U.S.C. § 1396p(d)(4)(B)(ii) "
        "(overriding AR MS H-111 p. 263's and OAC 317:35-5-41.6(a)(6)(B)(vii)'s "
        "narrower post-trust-establishment payback phrasing; see "
        "us-ar:medicaid-ltss-qit-payback-scope and "
        "us-ok:medicaid-ltss-mipt-payback-scope). "
        "Each person's own monthly unearned income validly deposited "
        "into a qualified income trust. Defaults to no deposits. Outside "
        "Washington, which has no qualified income trust exception under "
        "42 USC 1396p(d)(4)(B)(iii), the model excludes these deposits "
        "from gross unearned income without allowing a negative "
        "remainder. The Texas opening-month rule can "
        "also exclude an entire identified source after verification of "
        "subsequent full deposits. An unverified partial opening-month "
        "deposit invalidates the Texas trust for this screen, restoring "
        "both income streams including their deposits. Other trust "
        "legality, irrevocability, funding, payback terms, and deposit "
        "validity remain unmodeled."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396p#d_4_B",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/f-6800-qualified-income-trust",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=54",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month QIT deposit from carrying into later months.
        return 0
