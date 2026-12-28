from policyengine_us.model_api import *


class nd_tanf_ccap_pays_for_care(Variable):
    value_type = bool
    entity = SPMUnit
    label = "CCAP pays for child care claimed for North Dakota TANF"
    definition_period = MONTH
    calculate_output = calculate_output_add
    defined_for = StateCode.ND
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_30_10.htm"
    documentation = (
        "Report whether CCAP actually pays the provider any share of the "
        "claimed child care bill for this service month. Without an entry, "
        "use the modeled CCAP payment. In a multi-family input, report "
        "the flag for every family if reporting it for any in that month."
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("nd_ccap", period) > 0
