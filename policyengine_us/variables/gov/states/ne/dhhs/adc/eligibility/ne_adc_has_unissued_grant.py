from policyengine_us.model_api import *


class ne_adc_has_unissued_grant(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nebraska ADC grant case below the cash issuance minimum"
    definition_period = MONTH
    # Head Start counts qualifying months, including grants withheld before December.
    quantity_type = FLOW
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%203%20%2808-29-2022%29.pdf#page=3"
    defined_for = StateCode.NE

    def formula_2015_07_01(spm_unit, period, parameters):
        grant = spm_unit("ne_adc_calculated_grant", period)
        minimum = parameters(period).gov.states.ne.dhhs.adc.benefit.minimum_payment
        abolish_tanf = parameters(period.this_year).gov.hhs.tanf.abolish_tanf
        return (
            spm_unit("is_tanf_enrolled", period)
            & (grant > 0)
            & (grant < minimum)
            & (not abolish_tanf)
        )
