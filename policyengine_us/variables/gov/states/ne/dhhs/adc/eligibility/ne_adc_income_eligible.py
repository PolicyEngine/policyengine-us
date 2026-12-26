from policyengine_us.model_api import *


class ne_adc_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nebraska ADC income eligible"
    definition_period = MONTH
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1726",
        "https://dhhs.ne.gov/Pages/Title-468.aspx",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223#page=35",
    )
    defined_for = StateCode.NE

    def formula(spm_unit, period, parameters):
        # 468 NAC 3-001(A)(v)-(vi) tests only net earnings at application.
        # Unearned income still reduces the grant after the payment cap.
        countable_income = where(
            spm_unit("is_tanf_enrolled", period),
            spm_unit("ne_adc_countable_income", period),
            spm_unit("ne_adc_countable_earned_income", period),
        )
        need_standard = spm_unit("ne_adc_need_standard", period)
        return countable_income < need_standard
