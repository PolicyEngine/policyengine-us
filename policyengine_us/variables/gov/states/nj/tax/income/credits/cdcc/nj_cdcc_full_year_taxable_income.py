from policyengine_us.model_api import *


class nj_cdcc_full_year_taxable_income(Variable):
    value_type = float
    dtype = np.float64
    default_value = 0
    entity = TaxUnit
    label = "Full-year taxable income for New Jersey dependent care credit eligibility"
    documentation = (
        "From 2022, enter full-year New Jersey taxable income for every "
        "part-year resident, even if 12 months count. Zero means no annual "
        "income was entered and leaves eligibility to the resident return."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2022/1040i.pdf#page=44",
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2025/1040i.pdf#page=46",
    )
