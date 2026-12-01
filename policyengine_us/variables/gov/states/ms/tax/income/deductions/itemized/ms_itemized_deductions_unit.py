from policyengine_us.model_api import *


class ms_itemized_deductions_unit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Mississippi itemized deductions"
    unit = USD
    definition_period = YEAR

    reference = (
        "https://www.dor.ms.gov/sites/default/files/tax-forms/individual/80100221.pdf#page=15",
        "https://www.dor.ms.gov/sites/default/files/tax-forms/individual/80108228.pdf",  # Line 7
        "https://law.justia.com/codes/mississippi/title-27/chapter-7/article-1/section-27-7-17/",
        # Miss. Code Ann. 27-7-17(4), 2016 and 2020 editions.
        "https://law.justia.com/codes/mississippi/2016/title-27/chapter-7/article-1/section-27-7-17/",
        "https://law.justia.com/codes/mississippi/2020/title-27/chapter-7/article-1/section-27-7-17/",
        # 2017 instructions, Form 80-108 lines 7a to 7d.
        "https://taxsim.nber.org/historical_state_tax_forms/MS/2017/80100178.pdf#page=15",
        # 2025 instructions, PDF pages 15-16: Schedule A taxes paid and gaming losses.
        "https://www.dor.ms.gov/sites/default/files/tax-forms/individual/80100251%202.pdf#page=15",
        # 35 Miss. Admin. Code Pt. III, 2.11.100-103.
        "https://www.sos.ms.gov/adminsearch/ACCode/00000158c.pdf#page=20",
    )
    defined_for = StateCode.MS

    def formula(tax_unit, period):
        # itemized_deductions_less_salt already includes the federal miscellaneous
        # deduction above the 2% floor (Form 80-108 lines 7a to 7d before 2018), so
        # misc_deduction is not added again: Miss. Code Ann. 27-7-17(4) bars
        # deducting the same item more than once.
        # Apply the federal SALT limit, after its income-based phase-down, to
        # the taxes left once state income tax is removed.
        # Candidate: us-ms:salt-cap-state-income-tax
        real_estate_tax = tax_unit("ms_real_estate_tax_deduction", period)
        allowed_taxes = min_(real_estate_tax, tax_unit("salt_cap", period))
        deductions = tax_unit("itemized_deductions_less_salt", period) + allowed_taxes
        # Winnings reported by Mississippi casinos bear a separate 3% tax and are
        # not Mississippi income, and Mississippi gaming losses come off the
        # itemized deductions (Schedule A line 7b). Mississippi income here
        # leaves out all gambling winnings, including those from other states,
        # so the federal wagering losses deduction is left out as well.
        deductions = deductions - tax_unit("wagering_losses_deduction", period)
        allowed_share = tax_unit(
            "itemized_taxable_income_deductions_allowed_share", period
        )
        return deductions * allowed_share

    # Mississippi allows itemized deductions for gaming establishments and gender transition procedures
    # which are currently not modeled
