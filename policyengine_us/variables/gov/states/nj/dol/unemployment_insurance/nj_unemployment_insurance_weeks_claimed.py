from policyengine_us.model_api import *


class nj_unemployment_insurance_weeks_claimed(Variable):
    value_type = int
    entity = Person
    label = "New Jersey unemployment insurance weeks claimed"
    unit = "week"
    documentation = (
        "Number of weeks claimed in the benefit year that meet New Jersey's "
        "definition of unemployment in N.J.S.A. 43:21-19(m)(1): weeks in "
        "which the claimant is not engaged in full-time work and has "
        "remuneration, counted as N.J.S.A. 43:21-19(m)(2) directs, below the "
        "weekly benefit rate, or receives a self-employment assistance "
        "allowance. The weekly earnings inputs describe a representative week "
        "of such unemployment."
    )
    definition_period = YEAR
    default_value = 0
    reference = (
        # PDF pages 136-137
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_statute.pdf#page=136",
    )
    defined_for = StateCode.NJ
