from policyengine_us.model_api import *


class medicaid_ltss_long_term_care_insurance_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS monthly long-term care insurance benefit receipts"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly qualifying long-term care insurance benefit payments or "
        "medical reimbursements included in the applicant's reported gross "
        "unearned income. Colorado excludes long-term care insurance benefits "
        "from eligibility income under 10 CCR 2505-10 § 8.100.7.C.3 (counting "
        "them instead toward post-eligibility patient payment). Indiana "
        "excludes qualifying private long-term care insurance payments under "
        "IHCPPM § 2840.50.00 and 20 CFR 416.1103(a)(5) — covering both "
        "reimbursements for verified, already-paid medical services and "
        "advances restricted to paying future approved medical services "
        "(callers in Indiana should report only those qualifying "
        "reimbursements or restricted advances here, not unrestricted "
        "cash/indemnity payments). Arkansas excludes qualifying medical "
        "reimbursements and restricted future medical payments under "
        "20 CFR 416.1103(a)(5)(i)-(ii), POMS SI 00815.050, and AR MS H-112 "
        "(Code of AR Rules Part 1333, p. 265); under federal statute-first "
        "rules (42 U.S.C. § 1396b(f)(4)(C)), unrestricted fixed-rate cash "
        "indemnity payments remain countable unearned income and must not be "
        "reported here for Arkansas (month-scoped for Arkansas while "
        "preserving Batch 1 carry-forward for Colorado). In Iowa, "
        "unrestricted/retained LTCI payments and flat-rate per-diem indemnity "
        "benefits paid without regard to actual charges remain countable "
        "income under 42 U.S.C. § 1396b(f)(4)(C), 20 CFR § 416.1103(a)(5), "
        "441 IAC 75.80(1), and SSA POMS SI 00815.050 D.2.c.1 (ruling over "
        "Iowa HHS Employees' Manual Title 8 Ch. I printed p. 23 & Ch. E "
        "printed pp. 30 and 44; see "
        "us-ia:medicaid-ltss-flat-rate-ltci-actual-use-exclusion). Report "
        "total LTCI receipts included in reported gross unearned income here "
        "and also report only the qualifying medical-care reimbursement or "
        "restricted prospective payment portion under 20 CFR § 416.1103(a)(5) "
        "in ia_medicaid_ltss_qualifying_ltci_reimbursements to exclude it "
        "from Iowa's 300% Special Income and 125% MAIT ceilings (report "
        "nongovernmental social-service cash under 20 CFR § 416.1103(b)(3) "
        "separately in medicaid_ltss_excluded_non_income, and do not include "
        "direct insurer-to-provider payments under 20 CFR § 416.1103(a)(1) in "
        "gross income or either LTCI input)."
    )
    reference = (
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_2800.pdf#page=38",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1103.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0500815050",
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=265",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1103.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0500815050",
        "https://hhs.iowa.gov/media/4015/download#page=26",
        "https://hhs.iowa.gov/media/4011/download#page=35",
    )
