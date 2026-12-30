from policyengine_us.model_api import *


class nj_cdcc_qualifying_individuals(Variable):
    value_type = int
    entity = TaxUnit
    label = "Number of qualifying individuals for the New Jersey CDCC limit"
    documentation = (
        "For 2018 through 2020, enter the Form 2441 count from Worksheet J, "
        "line 5, if a child turned 13 during the year. Zero means no count "
        "was entered. The credit then uses federal eligibility and the "
        "federal award to infer the number of qualifying people."
    )
    unit = "person"
    definition_period = YEAR
    reference = (
        # Worksheet J, line 5.
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2018/1040i.pdf#page=38",
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2019/1040i.pdf#page=37",
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2020/1040i.pdf#page=36",
        # Form 2441 instructions, "Qualifying Person(s)".
        "https://www.irs.gov/pub/irs-prior/i2441--2018.pdf#page=1",
    )
    defined_for = StateCode.NJ
    default_value = 0
