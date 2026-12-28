from policyengine_us.model_api import *


class medicaid_ltss_excluded_non_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS federally excluded non-income receipts"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly federally excluded non-income receipts included within a "
        "person's reported gross monthly unearned income: (1) medical care "
        "or social services reimbursements for verified, already-paid "
        "medical services under 20 CFR 416.1103(a)(3), restricted "
        "payments or reimbursements for medical services under "
        "20 CFR 416.1103(a)(5) (including qualifying Indiana long-term "
        "care insurance medical reimbursements or restricted future "
        "medical advances under IHCPPM § 2840.50.00), and qualifying cash "
        "provided by a nongovernmental social-services program for medical "
        "or social services that is not income under 20 CFR 416.1103(b)(3); "
        "(2) Veterans Affairs Unusual Medical Expense (UME) reimbursements "
        "under 20 CFR 416.1103(a)(7) (including Georgia PAMMS § 2499); "
        "(3) qualifying payments based on status as a victim of Nazi "
        "persecution under Pub. L. 103-286 § 1(a) (applicable across all "
        "federally assisted need-based programs, including Georgia PAMMS "
        "§ 2499, Indiana Medicaid PM 3400 p. 30, and Idaho IDAPA "
        "16.03.05.720); (4) an already-reduced $90 VA nursing-facility "
        "pension award under 38 USC 5503(d) (Indiana Medicaid PM 2800 p. "
        "32; South Dakota ARSD 67:46:04:03(6); in Rhode Island, report an "
        "already-reduced $90 VA nursing-facility pension separately in "
        "ri_medicaid_ltss_reduced_va_pension instead of here because it "
        "replaces Rhode Island's $75 PNA under 210-RICR-50-00-8 "
        "§ 8.6(A)(1)(b)); (5) qualifying Alaska "
        "Native Claims Settlement Act (ANCSA) distributions, including "
        "Settlement Trust distributions (P.L. 119-22) and qualifying Native "
        "Corporation cash dividends up to $2,000 per year (43 USC 1626(c); "
        "POMS SI 00830.830) (Alaska); (6) VA Chapter 18 monetary allowances "
        "for children of Vietnam or Korea veterans excluded under 38 USC "
        "1833(c) (South Dakota ARSD 67:46:04:03(6)(f)); (7) VA continuing/"
        "unusual medical expense (CME/UME) reimbursements excluded under "
        "20 CFR 416.1103(a)(7) (e.g., Oklahoma, Kentucky, and Arkansas MS "
        "H-111 #2; callers may report VA CME/UME either here or in "
        "medicaid_ltss_va_aid_and_attendance_income without duplicating); "
        "and (8) verified partial returns or refunds of insurance premiums "
        "paid (even when labeled 'dividends' by an insurer) that are not "
        "income under SSA POMS SI 00815.250 (distinct from return-on-capital "
        "cash dividends from participating life-insurance policies, which "
        "remain countable unearned income under 42 U.S.C. § 1382a(a)(2)(F) "
        "and 20 CFR 416.1121(c)). Report only amounts included within gross "
        "unearned income without duplicating VA Aid and Attendance or "
        "Housebound allowances (medicaid_ltss_va_aid_and_attendance_income), "
        "qualifying LTCI reimbursements under 20 CFR 416.1103(a)(5) reported "
        "in medicaid_ltss_long_term_care_insurance_income or "
        "ia_medicaid_ltss_qualifying_ltci_reimbursements, or SSI receipts "
        "(medicaid_ltss_ssi_income). Defaults to zero."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1103.htm",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1121.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0500815250",
        "https://www.govinfo.gov/content/pkg/STATUTE-108/pdf/STATUTE-108-Pg1450.pdf#page=1",
        "https://www.law.cornell.edu/uscode/text/38/5503#d",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2499/",
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3400.pdf#page=30",
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_2800.pdf#page=38",
        "https://www.in.gov/dA/0080ff1385/Medicaid_PM_2800.pdf?language_id=1#page=32",
        "https://www.govinfo.gov/content/pkg/PLAW-119publ22/html/PLAW-119publ22.htm",
        "https://www.govinfo.gov/link/uscode/38/1833",
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:03",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
