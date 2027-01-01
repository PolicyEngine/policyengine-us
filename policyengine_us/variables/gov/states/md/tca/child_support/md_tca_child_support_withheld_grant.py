from policyengine_us.model_api import *


class md_tca_child_support_withheld_grant(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA withheld by the child support sanction"
    documentation = (
        "The part of the Maryland Temporary Cash Assistance grant that the "
        "child support sanction takes away. The family doesn't receive it, "
        "but SNAP counts it as income. The model assumes that the family "
        "already received SNAP when the parent stopped cooperating."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dhs.maryland.gov/documents/FIA/Action%20Transmittals-AT%20-%20Information%20Memo-IM/AT-IM2021/21-19%20AT%20-%20Amended%20TCA%20Sanction%20%28HB1313%29.pdf#page=4",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(j)",
    )

    def formula(spm_unit, period, parameters):
        # md_tca is the full grant times (1 - rate).
        rate = spm_unit("md_tca_child_support_sanction_rate", period)
        paid = spm_unit("md_tca", period)
        return np.divide(paid * rate, 1 - rate, out=np.zeros_like(paid), where=rate < 1)
