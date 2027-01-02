from policyengine_us.model_api import *


class s_corp_shareholder_health_insurance_premiums(Variable):
    value_type = float
    entity = Person
    label = "S corporation shareholder health insurance premiums"
    unit = USD
    documentation = (
        "Health insurance premiums that an S corporation pays or reimburses "
        "for an employee who, on any day of its tax year, owns more than 2% "
        "of its stock or of its voting power, counting stock that relatives "
        "or related entities own (sections 1372(b) and 318). The corporation "
        "reports them in Form W-2 box 1 but not in box 3 or 5: they are wages "
        "for income tax, and not for Social Security, Medicare or federal "
        "unemployment tax. That exclusion covers premiums paid under a plan "
        "for employees generally or for a class of employees (sections "
        "3121(a)(2)(B) and 3306(b)(2)(B)), so enter only those. Include "
        "premiums for qualified long-term care insurance that the corporation "
        "pays and reports the same way. These premiums are part of "
        "employment_income, not in addition to it: this input takes them out "
        "of payroll tax wages and leaves them in income tax wages. The "
        "self-employed health insurance deduction doesn't read this input. "
        "Enter the same premiums in health_insurance_premiums as well, or in "
        "long_term_health_insurance_premiums, on the insured person, for "
        "long-term care. Leave them out of s_corp_shareholder_medicare_wages, "
        "which holds the box 5 wages and describes the other inputs that the "
        "deduction needs."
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
    # Mostly the same dollars as health_insurance_premiums, so the same series.
    # Long-term care premiums entered here follow it too. The same premiums in
    # long_term_health_insurance_premiums follow medical care prices.
    uprating = "calibration.gov.hhs.cms.direct_purchase_premium_per_enrollee"
