from policyengine_us.model_api import *


class reported_qualified_business_tips(Variable):
    value_type = float
    entity = Person
    label = "Business tips that remain after each business's own income limit"
    unit = USD
    definition_period = YEAR
    default_value = -1
    uprating = "calibration.gov.irs.soi.employment_income_per_capita"
    documentation = (
        "The part of a person's business tips that remains after each "
        "business's own limit under 26 USC 224(c). For each business, take the "
        "smaller of its tips and its net income after its own deductions, but "
        "not less than zero. Then add up the results. Leave out tips from a "
        "specified service business. "
        "Enter this amount when a person has more than one business, or a "
        "profit from a specified service business of their own. The other "
        "inputs don't say which business paid the tips, so the model's own "
        "limit can then be too high or too low. For example, it leaves out "
        "partnership income that only shows in a combined partnership and S "
        "corporation total, or in self-employment earnings, next to a reported "
        "S corporation loss. It also takes an S corporation's health plan off "
        "the profit of the person's other business. If that other business or "
        "the partnership paid the tips, check who received the statement. "
        "With an S corporation loss and no separate positive profit, a "
        "partnership total or K-1 earnings cannot raise the limit. "
        "Enter zero when a business with a loss paid all the tips and another "
        "business made a profit. "
        "Treasury says that a partner can't deduct tips when the payer's "
        "statement goes to the partnership. The Form 1040 instructions limit "
        "tips to partnership income instead. Leave such tips out to follow "
        "Treasury. "
        "For 2025–28, enter all business tips before limits in "
        "self_employment_tip_income and the sum after limits here. This sum "
        "replaces the shared limit. Without the split, zero still applies "
        "when wages are zero and all tips are assigned to a business. "
        "Otherwise an entry without a split can raise the amount counted "
        "but cannot lower it. With neither entry, farm profit may still "
        "cover tips from a losing business. Only identifiable deductible "
        "business tips reduce qualified business income. "
        "A negative value means the amount is unknown."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/224#c",
        "https://www.ecfr.gov/current/title-26/section-1.224-1#p-1.224-1(e)",
        # Multiple Trades or Businesses Worksheet, column (j) and line 2.
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=105",
        # 91 FR 19035: tips on a statement that goes to a partnership.
        "https://www.federalregister.gov/documents/2026/04/13/2026-07104/occupations-that-customarily-and-regularly-received-tips-definition-of-qualified-tips",
    )
