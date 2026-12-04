from policyengine_us.model_api import *


class ca_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "California CalWORKs assistance unit size"
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=16",
    )

    # Per MPP 82-832.1(d), SSI/SSP recipients are excluded from the AU, so
    # they are left out of the size used for the MAP and MBSAC. Per MPP
    # 82-820.23, the caretaker relative of an SSI/SSP child stays in it.
    adds = ["ca_tanf_is_assistance_unit_member"]
