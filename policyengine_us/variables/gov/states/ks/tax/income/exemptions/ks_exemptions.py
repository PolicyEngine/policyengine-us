from policyengine_us.model_api import *


class ks_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas exemptions amount"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/kansas/chapter-79/article-32/section-79-32-121/",
        "https://ksrevisor.gov/statutes/chapters/ch79/079_032_0121b.html",
        "https://www.ksrevenue.gov/pdf/ip24.pdf#page=6",
        "https://www.ksrevenue.gov/faqs-taxii.html",
    )
    defined_for = StateCode.KS
    adds = "gov.states.ks.tax.income.exemptions.sources"
