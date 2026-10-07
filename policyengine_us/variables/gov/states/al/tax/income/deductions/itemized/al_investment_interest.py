from policyengine_us.model_api import *


class al_interest_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Alabama interest deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/alabama/2022/title-40/chapter-18/article-1/section-40-18-15/",
        # Code of Alabama Section 40-18-15
        "https://www.revenue.alabama.gov/ultraviewer/viewer/basic_viewer/index.html?form=2023/01/22f40schabdc_blk.pdf#page=1",
        # 2022 Schedule A (Form 1040)
        "https://www.revenue.alabama.gov/ultraviewer/viewer/basic_viewer/index.html?form=2022/06/21f40schabdc_blk.pdf#page=1",
        # 2021 Schedule A (Form 1040)
        # Ala. Admin. Code r. 810-3-15-.03(1)
        "https://www.revenue.alabama.gov/wp-content/uploads/2023/09/Phase-I-Administrative-Rule-Inventory-for-Alabama-Department-of-Revenue-8.30.2023.pdf",
        "https://www.revenue.alabama.gov/wp-content/uploads/2026/01/25f40bk.pdf#page=19",
    )
    defined_for = StateCode.AL

    # Form 40 allows mortgage interest before the federal Form 8396 credit.
    # PolicyEngine does not model that credit, so the federal deductible amount
    # already represents the allowable interest before the credit.
    adds = ["deductible_mortgage_interest", "investment_interest_expense"]
