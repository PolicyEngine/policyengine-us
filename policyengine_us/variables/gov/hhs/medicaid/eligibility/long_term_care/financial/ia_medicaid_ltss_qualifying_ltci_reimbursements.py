from policyengine_us.model_api import *


class ia_medicaid_ltss_qualifying_ltci_reimbursements(Variable):
    value_type = float
    entity = Person
    label = "Iowa Medicaid LTSS qualifying long-term care insurance medical/nursing-care reimbursements"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly portion of private long-term care insurance (LTCI) benefits "
        "ALREADY INCLUDED in medicaid_ltss_reported_gross_unearned_income (and "
        "medicaid_ltss_long_term_care_insurance_income) that qualifies as "
        "non-income under 42 U.S.C. § 1396b(f)(4)(C), 20 CFR § 416.1103(a)(5) "
        "(reimbursements for medical care/services already paid under (a)(5)(i) "
        "or restricted prospective payments for future medical care/services "
        "under (a)(5)(ii)), 441 IAC 75.80(1), and SSA POMS SI 00815.050 "
        "D.2.c.1. Under the statute-first ruling "
        "(us-ia:medicaid-ltss-flat-rate-ltci-actual-use-exclusion, overriding "
        "Iowa HHS Employees' Manual Title 8 Ch. I printed p. 23 & Ch. E "
        "printed pp. 30 and 44 / Youngberg), flat-rate per-diem indemnity "
        "LTCI benefits paid to the policyholder without regard to actual "
        "charges remain countable income even if applied to care and must NOT "
        "be reported here. Direct insurer-to-provider medical payments under "
        "20 CFR § 416.1103(a)(1) are third-party payments outside gross income "
        "and must not be included in gross income or reported here, and "
        "nongovernmental social-service cash under 20 CFR § 416.1103(b)(3) "
        "belongs in medicaid_ltss_excluded_non_income rather than this LTCI "
        "field (which is capped at medicaid_ltss_long_term_care_insurance_income "
        "and applies only when the active monthly gross-unearned source flows "
        "unreformed into QIT-adjusted unearned income). Qualifying amounts are "
        "excluded from both Iowa's 300% Special Income ceiling and Iowa's "
        "125% MAIT ceiling under Iowa Code ch. 633C. A monthly formula resets "
        "this input to 0 in unspecified months."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1103.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0500815050",
        "https://www.legis.iowa.gov/docs/iac/rule/11-26-2025.441.75.80.pdf",
        "https://hhs.iowa.gov/media/4015/download#page=26",
        "https://hhs.iowa.gov/media/4011/download#page=35",
        "https://www.legis.iowa.gov/docs/code/2026/633C.pdf",
    )

    def formula(person, period, parameters):
        return 0
