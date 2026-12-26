from policyengine_us.model_api import *


class s_corp_shareholder_health_insurance_premiums(Variable):
    value_type = float
    entity = Person
    label = "S corporation shareholder health insurance premiums"
    unit = USD
    documentation = (
        "Health insurance premiums that an S corporation pays or reimburses "
        "for an employee who owns more than 2% of it (section 1372(b)). The "
        "corporation reports them in Form W-2 box 1 but not in box 3 or 5: "
        "they are wages for income tax, and not for Social Security, Medicare "
        "or federal unemployment tax. That exclusion covers premiums paid "
        "under a plan for employees generally or for a class of employees "
        "(sections 3121(a)(2)(B) and 3306(b)(2)(B)), so enter only those. "
        "Include long-term care insurance premiums that the corporation pays "
        "and reports the same way. These premiums are part of "
        "employment_income, not in addition to it, and this input takes them "
        "out of payroll tax wages only. The self-employed health insurance "
        "deduction doesn't read this input: enter the same premiums in "
        "health_insurance_premiums, or in long_term_health_insurance_premiums "
        "for long-term care, as well. Leave them out of "
        "s_corp_shareholder_medicare_wages, which holds the box 5 wages."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s3121/#a-2",
        "https://uscode.house.gov/us/usc/t26/s3306/#b-2",
        "https://uscode.house.gov/us/usc/t26/s1372/",
        "https://www.irs.gov/pub/irs-drop/n-08-01.pdf#page=2",
        # "S corporation shareholders", under accident and health benefits
        "https://www.irs.gov/pub/irs-prior/p15b--2026.pdf#page=7",
    )
    # The same dollars as health_insurance_premiums, so the same series.
    uprating = "calibration.gov.hhs.cms.direct_purchase_premium_per_enrollee"
