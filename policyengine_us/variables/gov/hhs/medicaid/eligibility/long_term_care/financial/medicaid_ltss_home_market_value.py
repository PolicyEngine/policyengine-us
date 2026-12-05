from policyengine_us.model_api import *


class medicaid_ltss_home_market_value(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS home market value"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Explicit current market value of the home used in the separate "
        "Medicaid LTSS home-equity payment-bar calculation. Home equity is "
        "not treated as an ordinary countable resource by this input. In "
        "Virginia, DMAS M1460.150 measures home equity using tax-assessed "
        "value less encumbrances; supply "
        "va_medicaid_ltss_home_tax_assessed_value whenever Virginia "
        "tax-assessed value differs from fair market value. Because float32 "
        "storage loses cent precision above $131,072, supply "
        "medicaid_ltss_home_market_value_cents (integer cents) when testing "
        "exact-cent boundaries such as $752,000.01."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396p#f",
        "https://www.dmas.virginia.gov/media/hvka3cem/chapter-m14-long-term-care.pdf#page=147",
    )
