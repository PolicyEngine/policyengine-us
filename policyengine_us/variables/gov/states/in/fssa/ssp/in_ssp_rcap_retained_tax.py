from policyengine_us.model_api import *


class in_ssp_rcap_retained_tax(Variable):
    value_type = float
    entity = Person
    label = "Indiana RCAP qualifying state and local tax retention"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = "https://law.justia.com/codes/indiana/title-12/article-10/chapter-6/section-12-10-6-1/"
    unit = USD
