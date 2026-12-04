from policyengine_us.model_api import *


class medicaid_ltss_cost_of_care(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS cost of care"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Explicit monthly institutional or waiver cost-of-care input used in "
        "medically needy spenddown budgets. Callers must supply the applicable "
        "state-law rate: in Washington (WAC 182-513-1395 / 182-515-1508), the "
        "state-contracted daily rate times covered days (or average monthly "
        "state NF rate for a named HCS waiver); in Virginia (DMAS M1460.710 "
        "and 12VAC30-110-1080), the projected Medicaid reimbursement rate for "
        "institutional long-term care services (acute-care services are "
        "excluded from projection under 12VAC30-110-1080; actual incurred "
        "charges apply once incurred); in Pennsylvania (42 CFR § 435.831(g)(1) "
        "governing over 55 Pa. Code § 181.14(e)(7)'s private-rate wording; see "
        "us-pa:medicaid-ltss-projected-cost-of-care-rate), the projected "
        "Medicaid reimbursement rate for the facility level of care. This input "
        "is trusted rather than derived and does not represent a Medicaid "
        "benefit amount or patient liability."
    )
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-515-1508",
        "https://www.dmas.virginia.gov/media/hvka3cem/chapter-m14-long-term-care.pdf#page=205",
        "https://law.lis.virginia.gov/admincode/title12/agency30/chapter110/section1080/",
        "https://www.ecfr.gov/current/title-42/section-435.831",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter181/s181.14.html",
    )
