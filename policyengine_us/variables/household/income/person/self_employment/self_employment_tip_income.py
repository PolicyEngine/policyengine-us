from policyengine_us.model_api import *


class self_employment_tip_income(Variable):
    value_type = float
    entity = Person
    label = "Tips received through self-employment"
    unit = USD
    definition_period = YEAR
    default_value = -1
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
    documentation = (
        "The part of tip_income received through the person's own businesses. "
        "Reported business income must already include these tips. If you "
        "report $1,800 in business tips and zero business income, the "
        "deduction for those tips is zero. "
        "If you work in a listed occupation and have specified service "
        "profit, include all tips in tip_income and enter your own "
        "businesses' share here. Enter zero if all tips came from jobs. "
        "Under 26 USC 224(d)(2)(B), the employer's business matters. "
        "Enter tips from specified service employers in "
        "sstb_employer_tip_income, even outside the 11 codes below. "
        "Enter zero for none. The default of -1 means unknown. Only the "
        "excluded job tips are subtracted. Your amount says nothing about "
        "your spouse's employer. Alternatively, if all your job tips are "
        "excluded, set tipped_employer_is_sstb to true. On a joint return, "
        "marking only one filer true treats the other job as eligible. "
        "Mark both true if both jobs are excluded. "
        "With specified service profit and an unknown employer, "
        "the model assumes an eligible employer only for Treasury tipped "
        "occupation codes 102, 105, 107 to 110, 301, 303, 806, 809 and 810. "
        "Separately, setting tip_income_deduction_occupation_requirement_met "
        "to true claims Notice 2025-69 transition relief for a listed "
        "occupation and overrides the employer entries. "
        "A negative self_employment_tip_income means the split is unknown. "
        "The model assigns tips to wages first. In that case, a person "
        "with a business can count tips "
        "up to positive wages plus net business income. Tips alone remain "
        "eligible when no business is indicated. Under 26 USC 224(c), each "
        "business has its own limit, but this input doesn't say which "
        "business paid the tips. The model limits the tips of a person with "
        "one business to its profit after its own deductions. Several "
        "businesses share one limit: the reported profits less all "
        "deductions. That can be more or less than the law allows. A person "
        "whose own specified service business makes a profit can't count "
        "business tips, unless reported_qualified_business_tips gives the "
        "tips of the person's other businesses. In both cases, enter that "
        "amount and this input."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/224#c",
        "https://www.ecfr.gov/current/title-26/section-1.224-1#p-1.224-1(e)",
        "https://www.irs.gov/pub/irs-prior/f1040s1a--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=104",
    )
