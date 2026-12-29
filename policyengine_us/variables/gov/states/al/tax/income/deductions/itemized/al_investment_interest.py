from policyengine_us.model_api import *


class al_interest_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Alabama interest deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Alabama limits the interest deduction to the amount allowable for "
        "federal income tax purposes, so home mortgage interest on acquisition "
        "debt above the 26 U.S.C. 163(h)(3) limits is not deductible."
    )
    reference = (
        # Code of Alabama Section 40-18-15(a)(2)
        "https://law.justia.com/codes/alabama/2022/title-40/chapter-18/article-1/section-40-18-15/",
        # 2025 Form 40 instructions, Schedule A lines 10a through 14,
        # PDF pages 19-20, 31 (qualified vehicle loan interest worksheet)
        "https://www.revenue.alabama.gov/wp-content/uploads/2026/01/25f40bk.pdf#page=19",
        "https://uscode.house.gov/us/usc/t26/s163/#h-4",
        # 2021 Form 40 instructions, Schedule A lines 10a through 14: the
        # amount currently allowed for federal purposes
        "https://www.revenue.alabama.gov/wp-content/uploads/2022/06/21f40bk.pdf#page=19",
        # 2021 Schedule A (Form 40), line 11: qualified mortgage insurance
        # premiums
        "https://www.revenue.alabama.gov/wp-content/uploads/2022/06/21f40.pdf#page=3",
        # 2022 Schedule A (Form 40)
        "https://www.revenue.alabama.gov/ultraviewer/viewer/basic_viewer/index.html?form=2023/01/22f40schabdc_blk.pdf#page=1",
        # 2021 Schedule A (Form 40)
        "https://www.revenue.alabama.gov/ultraviewer/viewer/basic_viewer/index.html?form=2022/06/21f40schabdc_blk.pdf#page=1",
    )
    defined_for = StateCode.AL

    # Code of Alabama 40-18-15(a)(2): interest "limited to the amount
    # allowable as an interest deduction for federal income tax purposes in
    # the corresponding tax year", so mortgage interest follows the federal
    # acquisition-debt limits.
    adds = [
        "deductible_mortgage_interest",
        "investment_interest_expense",
        "deductible_mortgage_insurance_premiums",
        "auto_loan_interest_deduction",
    ]
