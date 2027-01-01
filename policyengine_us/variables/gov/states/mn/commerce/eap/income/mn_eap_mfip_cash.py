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
        "this program year counts. This is twelve times the MFIP cash and housing "
        "assistance grant of January, the month whose EAP rules the model uses. An "
        "entered tanf amount counts as it is."
    )
    defined_for = StateCode.MN
    reference = (
        # PDF pages 34, 88 and 89 (MFIP housing assistance grants count)
        "https://mn.gov/commerce-stat/pdfs/ffy26-eap-policy-manual.pdf#page=34",
        "https://mn.gov/commerce-stat/pdfs/ffy26-eap-policy-manual.pdf#page=88",
        "https://mn.gov/commerce-stat/pdfs/ffy26-eap-policy-manual.pdf#page=89",
        # PDF pages 34, 52 and 91
        "https://mn.gov/commerce-stat/pdfs/ffy27-eap-policy-manual.pdf#page=34",
        "https://mn.gov/commerce-stat/pdfs/ffy27-eap-policy-manual.pdf#page=52",
        "https://mn.gov/commerce-stat/pdfs/ffy27-eap-policy-manual.pdf#page=91",
    )

    def formula(spm_unit, period, parameters):
        received = max_(spm_unit("tanf", period), 0)
        if has_input_for_period(spm_unit.simulation, "tanf", period):
            return received
        january = add(
            spm_unit,
            period.first_month,
            ["mn_mfip", "mn_mfip_housing_assistance_grant"],
        )
        return where(received > 0, january * MONTHS_IN_YEAR, 0)
