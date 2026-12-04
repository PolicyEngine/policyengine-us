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
        "this variable for the statutory 6-month SSI-method deductible "
        "(WI-19-0011 pp. 29-30), while DHS Worksheet 04 / MEH §§ 27.6.1-27.6.2 "
        "Monthly Need uses wi_medicaid_ltss_private_pay_cost_of_care (facility "
        "private-pay rate or hospital average daily charge, falling back to "
        "medicaid_ltss_cost_of_care when omitted); Rhode Island uses the "
        "projected monthly private-pay rate ($10,190 NF, $22,350 ICF/I-DD, "
        "$55,500 LTH per 210-RICR-50-00-2 § 2.7(A)) for both the § 2.5(A) "
        "income ceiling and the § 2.5(B)(2)(a) excess-income absorption test "
        "(supplying ri_medicaid_ltss_private_pay_rate >= 0 whenever the "
        "private-pay rate differs from the Medicaid reimbursement rate, with "
        "medicaid_ltss_cost_of_care serving as the fallback projected "
        "private-pay rate only when ri_medicaid_ltss_private_pay_rate is "
        "omitted). In calendar-month spenddown states (MI, WI, RI), only "
        "months where cost of care is explicitly supplied are counted (no "
        "prior-month carry-forward). This value is supplied as an input rather "
        "than derived and does not represent a Medicaid benefit amount or "
        "patient liability."
    )
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-515-1508",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/545.pdf#page=21",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/27/27.6.htm",
        "https://rules.sos.ri.gov/regulations/part/210-50-00-2",
    )
