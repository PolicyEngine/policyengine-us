from policyengine_us.model_api import *


class ma_tafdc_full_disregard_months(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Months of full Massachusetts TAFDC earned income disregard this year"
    documentation = (
        "Enter the months of full disregard applicable to this member in the "
        "year, starting in January, including zero for an exhausted disregard. "
        "If blank, the client income test uses the partial disregard and "
        "the grant averages the standard duration subject to the income test."
    )
    default_value = -1
    reference = "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download"  # 704.281(A)
