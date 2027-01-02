from policyengine_us.model_api import *


class ma_tafdc_full_disregard_months(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Months of full Massachusetts TAFDC earned income disregard this year"
    documentation = (
        "Enter the months of full disregard applicable to this member in the "
        "year, including zero for an exhausted disregard. Only months with "
        "earnings while on aid use the balance, up to six months. For a family "
        "with no month on aid in the year, the entered months are spread "
        "evenly over the year. If blank, "
        "the client income test uses the partial disregard. The grant also "
        "uses it when the family qualifies only under the client test. "
        "Otherwise the grant averages the standard duration over the year."
    )
    default_value = -1
    reference = "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download"  # 704.281(A)
