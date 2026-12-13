from policyengine_us.model_api import *


class va_medicaid_ltss_home_tax_assessed_value(Variable):
    value_type = float
    entity = Person
    label = "Virginia Medicaid LTSS home tax-assessed value"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Tax-assessed value of the applicant's home used to compute home "
        "equity under Virginia DMAS M1460.150 (tax-assessed value minus "
        "encumbrances). A nonnegative value overrides "
        "medicaid_ltss_home_market_value for Virginia applicants; the "
        "default -1 means unspecified and falls back to "
        "medicaid_ltss_home_market_value."
    )
    reference = (
        "https://www.dmas.virginia.gov/media/hvka3cem/chapter-m14-long-term-care.pdf#page=147",
        "https://www.law.cornell.edu/uscode/text/42/1396p#f",
    )
