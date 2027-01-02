from policyengine_us.model_api import *


class ma_tafdc_full_disregard_months(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Months of full Massachusetts TAFDC earned income disregard this year"
    documentation = (
        "Enter the months of full disregard applicable to this member in the "
        "year, including zero for an exhausted disregard. Leave blank to "
        "use the standard duration subject to the household income test. "
        "The model spreads the months evenly over the year except that "
        "from 2022 a partner outside the teen's January unit whose income "
        "was not deemed uses the months in order when joining through a sibling."
    )
    default_value = -1
    reference = "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download"  # 704.281(A)
