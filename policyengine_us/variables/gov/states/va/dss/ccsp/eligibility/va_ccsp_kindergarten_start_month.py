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
        "A blank or zero uses is_in_k12_school, which defaults to true for ages "
        "5 through 17. The payment rate uses only is_in_k12_school for the "
        "whole year to determine school status. For a five-year-old, enter "
        "false there along with the start month for the preschool rate."
    )
    reference = (
        "https://law.lis.virginia.gov/vacode/title22.1/chapter14.1/section22.1-289.03/"
    )
