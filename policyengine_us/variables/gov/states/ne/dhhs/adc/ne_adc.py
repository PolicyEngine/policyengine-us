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
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%203%20%2808-29-2022%29.pdf#page=3",
    )
    defined_for = "ne_adc_eligible"

    def formula(spm_unit, period, parameters):
        maximum_benefit = spm_unit("ne_adc_maximum_benefit", period)
        unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        benefit = max_(maximum_benefit - unearned, 0)
        return min_(benefit, maximum_benefit)

    def formula_2015_08_30(spm_unit, period, parameters):
        payment = ne_adc.formula(spm_unit, period, parameters)
        p = parameters(period).gov.states.ne.dhhs.adc.benefit
        return where(payment >= p.minimum_payment, payment, 0)

    def formula_2022_08_29(spm_unit, period, parameters):
        payment = ne_adc.formula_2015_08_30(spm_unit, period, parameters)
        return np.floor(payment)
