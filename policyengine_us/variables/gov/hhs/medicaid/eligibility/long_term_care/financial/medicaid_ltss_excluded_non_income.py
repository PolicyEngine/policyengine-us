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
        "person's reported gross monthly unearned income whose independent "
        "federal statutory or SSI non-income exclusions survive 42 USC "
        "1396b(f)(4)(C)'s bar on 42 USC 1382a(b) SSI disregards: qualifying "
        "payments based on status as a victim of Nazi persecution under "
        "Pub. L. 103-286 § 1(a) (applicable across all federally assisted "
        "need-based programs, including Georgia PAMMS § 2499, Indiana "
        "Medicaid PM 3400 p. 30, and Idaho IDAPA 16.03.05.720), an "
        "already-reduced $90 VA nursing-facility pension award under 38 USC "
        "5503(d) (Indiana Medicaid PM 2800 p. 32; South Dakota ARSD "
        "67:46:04:03(6)), qualifying Alaska Native Claims Settlement Act "
        "(ANCSA) Settlement Trust distributions excluded under P.L. 119-22 "
        "(Alaska), VA Chapter 18 monetary allowances for children of Vietnam "
        "or Korea veterans excluded under 38 USC 1833(c) (South Dakota ARSD "
        "67:46:04:03(6)(f)), VA continuing/unusual medical expense (CME/UME) "
        "reimbursements excluded under 20 CFR 416.1103(a)(7) (e.g., Oklahoma, "
        "Kentucky, and Arkansas MS H-111 #2; callers may report VA CME/UME "
        "either here or in medicaid_ltss_va_aid_and_attendance_income without "
        "duplicating), and qualifying cash provided by a nongovernmental "
        "social-services program for medical or social services that is not "
        "income under 20 CFR 416.1103(b)(3). Report only amounts included "
        "within gross unearned income without duplicating VA Aid and "
        "Attendance or Housebound allowances "
        "(medicaid_ltss_va_aid_and_attendance_income), qualifying LTCI "
        "reimbursements under 20 CFR 416.1103(a)(5), or SSI receipts "
        "(medicaid_ltss_ssi_income). Defaults to zero."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/STATUTE-108/pdf/STATUTE-108-Pg1450.pdf#page=1",
        "https://www.law.cornell.edu/uscode/text/38/5503#d",
        "https://www.govinfo.gov/content/pkg/PLAW-119publ22/html/PLAW-119publ22.htm",
        "https://www.govinfo.gov/link/uscode/38/1833",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1103.htm",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2499/",
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3400.pdf#page=30",
        "https://www.in.gov/dA/0080ff1385/Medicaid_PM_2800.pdf?language_id=1#page=32",
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:03",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
