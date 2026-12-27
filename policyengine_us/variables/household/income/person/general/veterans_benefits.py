from policyengine_us.model_api import *


class veterans_benefits(Variable):
    value_type = float
    entity = Person
    label = "Veterans benefits"
    unit = USD
    documentation = (
        "Tax-exempt payments for past military service: benefits the "
        "Department of Veterans Affairs pays, such as disability compensation, "
        "pensions, and dependency and indemnity compensation to survivors, "
        "as well as Combat-Related Special Compensation (CRSC), "
        "which the military departments pay under 10 U.S.C. 1413a. "
        "38 U.S.C. 5301(a)(1) exempts VA benefits from taxation, and IRS "
        "Publication 525 lets retirees exclude CRSC from income, so federal "
        "gross income leaves both out. Census money income counts VA payments "
        "as veterans' payments, and household and SPM benefits include this "
        "variable. For VA education payments, enter the portion SNAP counts "
        "as unearned income here and the portion SNAP excludes under "
        "educational_assistance. Identify any VA cash in educational_assistance "
        "using va_educational_assistance_cash, which the Schedule A sales tax "
        "tables and three state credits count. "
        "Enter taxable military retirement pay in military_retirement_pay. "
        "The model infers is_veteran from this income, so set is_veteran "
        "to false for a survivor or dependent without qualifying service."
    )
    definition_period = YEAR
    uprating = "gov.ssa.uprating"
    reference = (
        "https://www.law.cornell.edu/uscode/text/38/5301#a_1",
        "https://www.law.cornell.edu/uscode/text/10/1413a",
        "https://www.irs.gov/pub/irs-prior/p525--2024.pdf#page=19",
        "https://www2.census.gov/programs-surveys/cps/methodology/Appendix%20A%20P60-200%20income%20measurement%20definition.pdf#page=3",
    )
