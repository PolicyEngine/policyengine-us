from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ccap._family import (
    family_total,
    monthly_report,
)


class ky_ccap_child_care_worker_exclusion_applies(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Kentucky CCAP verified child care worker exclusion applies"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        # PDF pages 5-6
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=5",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=6",
    )

    def formula_2022_10(spm_unit, period, parameters):
        # Section 4(3), now (4), began mid-month. Check the end of the month
        # so the October report can certify a determination from October 24.
        p = parameters(period.stop).gov.states.ky.dcbs.ccap.income
        person = spm_unit.members
        name = "ky_ccap_child_care_worker_income_exclusion"
        stored = person("ky_ccap_child_care_worker_income_exclusion", period)
        verified = monthly_report(person, name, period, stored)
        caregiver = person("ky_ccap_is_caretaker", period)
        certified = family_total(spm_unit, period, caregiver & (verified == 1))
        return p.worker_exclusion_in_effect & (certified > 0)
