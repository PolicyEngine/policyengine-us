from policyengine_us.model_api import *


class wa_pte_assessor_approved_value(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    label = "Assessor-approved frozen valuation of the Washington principal residence"
    documentation = (
        "Enter the frozen valuation under former RCW 84.36.381(6), including "
        "subsequent improvements and capped at the residence's true and fair "
        "value on January 1 of the assessment year. The exemption applies to this amount. "
        "Enter it for every collection year, even when it has not changed. The "
        "model never raises it, and a year without an entry gets no exemption."
    )
    quantity_type = STOCK
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.WA
    reference = (
        "https://lawfilesext.leg.wa.gov/biennium/2023-24/Htm/Bills/Session%20Laws/House/1355-S.SL.htm",  # Former RCW 84.36.381(6)
        "https://app.leg.wa.gov/WAC/default.aspx?cite=458-16A-140",  # (7)
    )

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve the approved valuation before applying the exemption rate.
        # Reforms using update_variable must repeat this override to keep float64.
        self.dtype = np.float64
