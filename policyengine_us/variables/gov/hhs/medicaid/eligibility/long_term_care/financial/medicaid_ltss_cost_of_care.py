from policyengine_us.model_api import *


class medicaid_ltss_cost_of_care(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS cost of care"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Explicit monthly institutional (or WA HCS waiver) cost of care used "
        "in state medically needy / institutional spenddown screens. The rate "
        "basis varies by state law: Washington uses the state-contracted "
        "daily institutional rate or average state NF rate for named HCS "
        "waivers (WAC 182-513-1395, 182-515-1508); Virginia and Pennsylvania "
        "use the Medicaid reimbursement rate (DMAS M1460.710; 42 CFR "
        "§ 435.831(g)(1)); Michigan uses the private LTC rate or actual "
        "hospital charge reduced by liable third-party payments for the "
        "specific calendar month tested (MDHHS BEM 545 Exhibit IC, p. 21); "
        "Wisconsin uses the projected Medicaid reimbursement rate entered on "
        "this variable for the approved 6-month SSI-method deductible "
        "(WI-19-0011 pp. 29-30 & 42 CFR § 435.831(g)); Rhode Island uses the "
        "projected Medicaid reimbursement rate entered on this variable for "
        "the approved-plan spenddown deduction (Current RI State Plan p. 5 & "
        "42 CFR § 435.831(g)), while comparing SSI-method countable income "
        "against the projected monthly private-pay rate ceiling ($10,190 NF, "
        "$22,350 ICF/I-DD, $55,500 LTH per 210-RICR-50-00-2 §§ 2.5(A) & "
        "2.7(A) via ri_medicaid_ltss_private_pay_rate when supplied, or the "
        "published ceiling selected by ri_medicaid_ltss_facility_type when "
        "omitted); Louisiana uses the monthly facility care cost converted at "
        "30.4167 days per full month (LDH H-1041.4, e.g. $3,041.67/month at "
        "$100/day); West Virginia uses the monthly NF/ICF-IID Medicaid rate "
        "converted at 30 days per full month (WV IMM § 24.7.2.D.1, e.g. "
        "$3,000/month at $100/day) and does not project acute-care hospital "
        "stays (SPA WV-25-0003 p. 11 & 42 CFR § 435.831(g)(1) — supply actual "
        "incurred acute hospital bills via medicaid_ltss_medically_needy_expenses); "
        "Maryland uses the 30.3-day monthly conversion for COMAR "
        "10.09.24.10D(6) L98 institutional LTSS eligibility (Maryland Medicaid "
        "Manual §§ 1000.2, 1000.6, 1000.8; Maryland Coverage Group Guide p. 9; "
        "COMAR 10.09.24.10D(8) L99 spend-down covers non-LTSS State Plan "
        "services only and excludes LTC facility cost of care), excluding "
        "acute-care hospital stays under 42 CFR § 435.831(g)(1); North "
        "Carolina, Kansas, and Nebraska project only non-acute NF/ICF-IID "
        "institutional care at the Medicaid reimbursement rate (not acute-care "
        "hospital stays per 42 CFR § 435.831(g)(1), 10A NCAC 23E .0209-.0210, "
        "K.A.R. 129-6-54 / 129-6-111, and 477 NAC ch. 22 § 005 — supply actual "
        "incurred acute hospital bills via medicaid_ltss_medically_needy_expenses). "
        "In explicit-month spenddown states (MI, WI, RI, LA, WV, MD, NC, KS, "
        "NE, UT, MT, ND, MA, MN, MO), "
        "prior-month cost-of-care inputs are not carried forward. This value "
        "is supplied as an input rather than derived and does not represent a "
        "Medicaid "
        "benefit amount or patient liability."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.831",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-515-1508",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/545.pdf#page=21",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/27/27.6.htm",
        "https://rules.sos.ri.gov/regulations/part/210-50-00-2",
        "https://www.medicaid.gov/medicaid/spa/downloads/WV-25-0003.pdf#page=11",
        "https://regs.maryland.gov/us/md/exec/comar/10.09.24.10",
        "https://www.law.cornell.edu/regulations/north-carolina/10A-N-C-Admin-Code-23E-0203",
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-129-6-111",
        "https://www.law.cornell.edu/regulations/nebraska/477-Neb-Admin-Code-ch-22-SS-005",
    )
