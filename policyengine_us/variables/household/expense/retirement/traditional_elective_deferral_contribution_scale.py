from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.retirement._elective_deferral_scales import (
    elective_deferral_scales,
)


class traditional_elective_deferral_contribution_scale(Variable):
    value_type = float
    entity = Person
    label = "Traditional 401(k) and 403(b) elective deferral contribution scale"
    unit = "/1"
    definition_period = YEAR
    documentation = (
        "Common share for plans requiring Roth catch-up after fixed pretax "
        "payments. The employer pretax ceiling is separate from the shared "
        "federal limit. Only the 403(b) can use service room."
    )
    reference = (
        # SECURE 2.0 Act section 603(a), adding IRC section 414(v)(7).
        "https://www.govinfo.gov/content/pkg/PLAW-117publ328/pdf/PLAW-117publ328.pdf#page=933",
        "https://www.irs.gov/pub/irs-drop/n-23-62.pdf#page=6",
    )

    def formula(person, period, parameters):
        return person("elective_deferral_contribution_scale", period)

    def formula_2026(person, period, parameters):
        allowance = person("k403b_usable_long_service_catch_up_allowance", period)
        return elective_deferral_scales(person, period, parameters, allowance)[1]
