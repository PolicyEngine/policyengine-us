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
        "From August 2023, the center rate changes to school age on August 1 "
        "of the school year in which kindergarten starts. January through "
        "June starts use the previous August. The income test uses the actual "
        "start month. A blank or zero uses annual is_in_k12_school, which "
        "defaults to true for ages 5 through 17. Enter false for a five-year-old "
        "outside school without a start date. The preschool rate then applies "
        "through July, or all year if the age is exactly 5."
    )
    reference = (
        "https://law.lis.virginia.gov/vacode/title22.1/chapter14.1/section22.1-289.03/"
    )
