from policyengine_us.model_api import *


class nj_cdcc_qualifying_individuals(Variable):
    value_type = int
    entity = TaxUnit
    label = "Number of qualifying individuals for the New Jersey CDCC limit"
    documentation = (
        "Number of qualifying individuals claimed on federal Form 2441, which "
        "sets the New Jersey Child and Dependent Care Credit limit from 2018 "
        "through 2020. The formula counts them from annual ages. Supply the "
        "number on the form when it differs, as when a child turned 13 during "
        "the year and is claimed for care before the birthday."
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
    adds = ["count_cdcc_eligible"]
