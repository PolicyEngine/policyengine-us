from policyengine_us.model_api import *


class nd_tanf_ccap_pays_for_care(Variable):
    value_type = bool
    entity = SPMUnit
    label = "CCAP pays for child care claimed for North Dakota TANF"
    definition_period = MONTH
    # Use the reported month only. Longer periods aggregate reported months.
    calculate_output = calculate_output_add
    defined_for = StateCode.ND
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_10.htm"
    documentation = (
        "Report whether CCAP actually pays the provider any share of the "
        "claimed child care bill for this service month."
    )
