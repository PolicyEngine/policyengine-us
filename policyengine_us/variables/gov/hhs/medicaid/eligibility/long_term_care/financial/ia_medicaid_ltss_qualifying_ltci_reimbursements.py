from policyengine_us.model_api import *


class ia_medicaid_ltss_qualifying_ltci_reimbursements(Variable):
    value_type = float
    entity = Person
    label = "Iowa Medicaid LTSS qualifying long-term care insurance medical/nursing-care reimbursements"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly portion of private long-term care insurance (LTCI) benefits "
        "ALREADY INCLUDED in medicaid_ltss_reported_gross_unearned_income (and "
        "medicaid_ltss_long_term_care_insurance_income) that qualifies as "
        "non-income under 20 CFR § 416.1103(a)(5)(i)-(ii) (reimbursements for "
        "medical or social services already paid, or restricted prospective "
        "payments paid to cover future medical or social services) and Iowa "
        "HHS Employees' Manual, Title 8, Chapter I (printed p. 23 / PDF p. 26) "
        "and Chapter E (printed pp. 30 and 44 / PDF pp. 35 and 49). Direct "
        "insurer-to-provider medical payments under 20 CFR § 416.1103(a)(1) "
        "are third-party payments that are never income to the applicant; do "
        "not include them in gross income or report them here (this deduction "
        "is capped at medicaid_ltss_long_term_care_insurance_income and "
        "applies only when monthly reported or direct gross unearned income is "
        "supplied, so it cannot reduce unrelated pension or annual SSI income). "
        "Qualifying amounts are excluded from both Iowa's 300% Special Income "
        "ceiling and Iowa's 125% Medical Assistance Income Trust (MAIT) "
        "ceiling under Iowa Code ch. 633C, whereas unrestricted/retained LTCI "
        "payments remain countable income. A monthly formula resets this input "
        "to 0 in unspecified months."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1103.htm",
        "https://hhs.iowa.gov/media/4015/download#page=26",
        "https://hhs.iowa.gov/media/4011/download#page=35",
        "https://hhs.iowa.gov/media/4011/download#page=49",
        "https://www.legis.iowa.gov/docs/code/2026/633C.pdf",
    )

    def formula(person, period, parameters):
        return 0
