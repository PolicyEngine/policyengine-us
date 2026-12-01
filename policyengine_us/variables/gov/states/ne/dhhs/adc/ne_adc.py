from policyengine_us.model_api import *


class ne_adc(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nebraska Aid to Dependent Children (ADC)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=43-512",
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1713",
        "https://public-dhhs.ne.gov/nfocus/Manuals/NAC468/nac468/3_002_rounded_down_payment.htm",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%203%20%2808-29-2022%29.pdf#page=3",
    )
    defined_for = "ne_adc_eligible"

    def formula(spm_unit, period, parameters):
        return spm_unit("ne_adc_calculated_grant", period)

    def formula_2015_07_01(spm_unit, period, parameters):
        grant = spm_unit("ne_adc_calculated_grant", period)
        minimum = parameters(period).gov.states.ne.dhhs.adc.benefit.minimum_payment
        return where(grant >= minimum, np.floor(grant), 0)
