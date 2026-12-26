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
        "Enter zero for employee tips only. Employee tips stay eligible when "
        "the person's own specified service business makes a profit, but the "
        "model needs this input to see them. A negative value means the split "
        "is unknown. In that case, a person with a business can count tips "
        "up to positive wages plus net business income. Tips alone remain "
        "eligible when no business is indicated. Under 26 USC 224(c), each "
        "business has its own limit. Because this input does not identify "
        "which business received the tips, the model uses the most the law "
        "can allow across businesses: each kind of business's profit after "
        "its own deductions, floored at zero and added up. That is too much "
        "when the tips came from a business that earned less than the tips "
        "while another business made a profit. A profit from the person's own "
        "specified service business is the exception. The model then allows "
        "no business tips, even if another business received them."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/224#c",
        "https://www.ecfr.gov/current/title-26/section-1.224-1#p-1.224-1(e)",
        "https://www.irs.gov/pub/irs-prior/f1040s1a--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=104",
    )
