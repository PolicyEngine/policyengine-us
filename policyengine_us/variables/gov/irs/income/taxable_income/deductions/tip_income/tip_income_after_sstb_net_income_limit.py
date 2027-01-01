from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.tip_income.tip_income_deduction import (
    limit_self_employment_tips,
    tips_outside_excluded_employer,
)


class tip_income_after_sstb_net_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Tip income after the SSTB business net income limit"
    unit = USD
    definition_period = YEAR
    default_value = -1
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=100",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=104",
    )
    documentation = (
        "Employee tips plus business tips after the section 224(c) limit. "
        "During transition relief, enter a lower total if separate business "
        "limits reduce it further. A negative entry uses the ordinary calculation. "
        "Use self_employment_tip_income for the business share and "
        "reported_qualified_business_tips for its separately limited amount."
    )

    def formula(person, period, parameters):
        tips, business = tips_outside_excluded_employer(person, period)
        return limit_self_employment_tips(person, period, tips, business)
