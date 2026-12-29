from policyengine_us.model_api import *


class va_ccsp_kindergarten_start_month(Variable):
    value_type = int
    default_value = 0
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.VA
    label = "Virginia CCSP kindergarten start month (YYYYMM)"
    documentation = (
        "Enter the year and month kindergarten starts, for example 202508. "
        "From August 2023, a five-year-old receives the preschool center rate "
        "before that month and the school-age rate starting that month. "
        "A blank or zero uses annual is_in_k12_school for school status. "
        "It defaults to true for ages 5 through 17. Enter false for a "
        "five-year-old who has not started school if no date is available."
    )
    reference = (
        "https://law.lis.virginia.gov/vacode/title22.1/chapter14.1/section22.1-289.03/"
    )
