from policyengine_us.model_api import *


class self_employment_tip_income(Variable):
    value_type = float
    entity = Person
    label = "Tips received through self-employment"
    unit = USD
    definition_period = YEAR
    default_value = -1
    uprating = "calibration.gov.irs.soi.employment_income"
    documentation = (
        "The part of tip_income received through the person's own businesses. "
        "Reported business income must already include these tips. If you "
        "report $1,800 in business tips and zero business income, the "
        "deduction for those tips is zero. "
        "Enter zero for employee tips only. With specified service profit "
        "and an unknown employer, "
        "the model assumes an eligible employer only for Treasury tipped "
        "occupation codes 102, 105, 107 to 110, 301, 303, 806, 809 and 810. "
        "US Department of Labor figures don't show at least five employees in "
        "eligible industries for each other one for codes 101, 103, 104, 106, "
        "302, 304, 401 to 409, 801 to 805, 807 and 808. For these and for the "
        "codes of every other group, employee tips count only if "
        "tip_income_deduction_occupation_requirement_met is entered as true. "
        "Enter tipped_employer_is_sstb as true if every employer is a "
        "specified service business. On a joint return this identifies the "
        "other spouse's employer as allowed unless both enter true. For "
        "mixed employers, include all tips in tip_income and enter the "
        "excluded employers' tips in sstb_employer_tip_income instead. "
        "Without this business split, wages are the first source of tips. "
        "Enter tip_income_deduction_occupation_requirement_met as true "
        "to claim Notice 2025-69 "
        "relief for a listed occupation. A negative value means the split "
        "is unknown. In that case, a person with a business can count tips "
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
