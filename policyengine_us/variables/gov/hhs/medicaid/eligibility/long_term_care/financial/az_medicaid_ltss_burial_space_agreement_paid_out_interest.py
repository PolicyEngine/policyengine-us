from policyengine_us.model_api import *


class az_medicaid_ltss_burial_space_agreement_paid_out_interest(Variable):
    value_type = float
    entity = Person
    label = "Arizona Medicaid LTSS paid-out interest from an excluded burial-space purchase agreement"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly interest earned on an excluded burial-space purchase agreement "
        "(42 U.S.C. § 1382b(a)(2)(B)) that is regularly paid out to the "
        "applicant (not left to accumulate) and ALREADY INCLUDED in reported "
        "interest / gross unearned income. Because a burial-space purchase "
        "agreement is excluded under 42 U.S.C. § 1382b(a)(2)(B), its interest "
        "is outside 42 U.S.C. § 1382a(b)(23) (which covers only resources not "
        "excluded under § 1382b(a)) and is excluded under 42 U.S.C. "
        "§ 1382a(b)(16) and 20 CFR § 416.1124(c)(15) only if left to "
        "accumulate; paid-out interest is therefore countable unearned income "
        "under A.A.C. R9-28-408(B), overriding AHCCCS EPM 606.KK's unqualified "
        "burial-account exclusion under statute-first conflict "
        "us-az:medicaid-ltss-burial-space-agreement-interest-exclusion. Do NOT "
        "enter interest from a separately designated burial fund excluded under "
        "42 U.S.C. § 1382b(d)(1): that interest is excluded under 42 U.S.C. "
        "§ 1382a(b)(23)(B) even if paid out. A monthly formula resets this "
        "input to 0 in unspecified months."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1382a/",
        "https://uscode.house.gov/us/usc/t42/s1382b/",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1124.htm",
        "https://apps.azsos.gov/public_services/Title_09/9-28.pdf#page=24",
        "https://epm.azahcccs.gov/epmplus/Policy/Chapter_600_Income_Eligibility/606_Types_of_Income/KK_Interest_and_Dividends.htm",
    )

    def formula(person, period, parameters):
        return 0
