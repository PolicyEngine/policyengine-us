from policyengine_us.model_api import *


class mt_401k_recovered_basis(Variable):
    value_type = float
    entity = Person
    label = (
        "Montana recovered basis in tax-exempt 401(k) distributions excluding rollovers"
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0230/section_0370/0150-0300-0230-0370.html"
