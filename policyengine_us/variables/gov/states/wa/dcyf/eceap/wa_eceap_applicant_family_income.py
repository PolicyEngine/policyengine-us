from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dcyf.eceap.wa_eceap_income_eligible import (
    eceap_income_and_size,
)


class wa_eceap_applicant_family_income(Variable):
    value_type = float
    entity = Person
    label = "Annual family income assessed for a Washington ECEAP applicant"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WA
    documentation = (
        "Countable income in annual dollars assessed for each applicant in "
        "the application month. Preschool and Birth to Three use the same "
        "income assessment, with separate eligibility thresholds."
    )
    reference = (
        # PDF pages 44-45
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2024-25-ECEAP-Performance-Standards.pdf#page=50",
        # PDF pages 48-49
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/ECEAP-2026-27performancestandards.pdf#page=48",
        "https://www.dcyf.wa.gov/sites/default/files/forms/05-006.pdf#page=8",
    )

    def formula(person, period, parameters):
        income, _, _ = eceap_income_and_size(person, period, parameters)
        return income
