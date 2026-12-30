from policyengine_us.model_api import *


class mn_ccap_registration_fee(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Minnesota CCAP registration fee paid on the family's behalf"
    defined_for = StateCode.MN
    reference = (
        # DHS-6443D registration fee maximums; Minnesota CCAP Policy Manual
        # section 9.3.6; Minn. Stat. 142E.17 subd. 1(i).
        "https://www.revisor.mn.gov/statutes/cite/142E.17",
    )
    documentation = (
        "Enter the registration fee in the month the provider charges it. "
        "A yearly entry is split over twelve months. From February 2025, "
        "the model pays up to two maximum fees per child in a calendar year, "
        "added up for the family and based on the home's county. It pays "
        "nothing while all the family's care is "
        "legal nonlicensed."
    )
