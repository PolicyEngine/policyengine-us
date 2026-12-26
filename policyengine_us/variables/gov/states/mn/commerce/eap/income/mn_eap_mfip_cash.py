from policyengine_us.model_api import *


class mn_eap_mfip_cash(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Minnesota EAP yearly equivalent of one month of MFIP cash"
    documentation = (
        "EAP counts one month of income before the application, and takes "
        "applications from October 1 to June 1. The MFIP standards rise each "
        "October 1, so the year's average can hold months that no application of "
        "this program year counts. This is twelve times the MFIP cash of January, "
        "the month whose EAP rules the model uses. An entered tanf amount counts "
        "as it is."
    )
    defined_for = StateCode.MN
    reference = (
        # PDF pages 34 and 88
        "https://mn.gov/commerce-stat/pdfs/ffy26-eap-policy-manual.pdf#page=34",
        "https://mn.gov/commerce-stat/pdfs/ffy26-eap-policy-manual.pdf#page=88",
        # PDF pages 34 and 52
        "https://mn.gov/commerce-stat/pdfs/ffy27-eap-policy-manual.pdf#page=34",
        "https://mn.gov/commerce-stat/pdfs/ffy27-eap-policy-manual.pdf#page=52",
    )

    def formula(spm_unit, period, parameters):
        received = max_(spm_unit("tanf", period), 0)
        calculated = spm_unit("tanf_if_takes_up", period)
        january = spm_unit("mn_mfip", period.first_month) * MONTHS_IN_YEAR
        return where((received > 0) & (received == calculated), january, received)
