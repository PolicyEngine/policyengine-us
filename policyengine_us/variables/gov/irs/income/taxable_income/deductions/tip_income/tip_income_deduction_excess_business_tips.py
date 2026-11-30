from policyengine_us.model_api import *


class tip_income_deduction_excess_business_tips(Variable):
    value_type = float
    entity = Person
    label = "Qualified business tips above the net income limit"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "For each trade or business, subtract its nonnegative net income "
        "after allocable deductions from its qualified tips and floor the "
        "excess at zero. Enter the sum of those excess amounts. Enter zero "
        "if all tips are employee tips or fall within their business limits. "
        "When omitted, the model treats tips as coming from a single business "
        "if the person is marked self-employed or has nonzero Schedule C "
        "self-employment income. Otherwise it treats the tips as employee tips."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=100",
        # PDF pages 104-105
        "https://www.irs.gov/pub/irs-pdf/i1040gi.pdf#page=104",
    )
