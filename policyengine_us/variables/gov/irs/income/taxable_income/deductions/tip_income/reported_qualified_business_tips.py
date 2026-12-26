from policyengine_us.model_api import *


class reported_qualified_business_tips(Variable):
    value_type = float
    entity = Person
    label = "Business tips that remain after each business's own income limit"
    unit = USD
    definition_period = YEAR
    default_value = -1
    uprating = "calibration.gov.irs.soi.employment_income"
    documentation = (
        "The part of a person's business tips that remains after each "
        "business's own limit under 26 USC 224(c). For each business, take the "
        "smaller of its tips and its net income after its own deductions, but "
        "not less than zero. Then add up the results. Leave out tips from a "
        "specified service business. "
        "Enter this amount when a person has more than one business, or a "
        "profit from a specified service business of their own. The other "
        "inputs don't say which business paid the tips, so the model's own "
        "limit can then be too high or too low. For example, enter zero when "
        "an S corporation with a loss paid all the tips and the person also "
        "has self-employment earnings from a partnership, or when a "
        "partnership with a loss paid them and the combined partnership and S "
        "corporation income shows a profit of the S corporation. "
        "When entered, this amount replaces the model's own limit. It can't "
        "exceed the business tips, so enter self_employment_tip_income too. "
        "A negative value means the amount is unknown."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/224#c",
        "https://www.ecfr.gov/current/title-26/section-1.224-1#p-1.224-1(e)",
        # Multiple Trades or Businesses Worksheet, column (j) and line 2.
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=105",
    )
