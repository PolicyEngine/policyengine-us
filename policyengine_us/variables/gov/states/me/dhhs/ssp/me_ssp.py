from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.ssp.me_ssp_eligible import (
    _couple_rate_applies,
)


class me_ssp(Variable):
    value_type = float
    entity = Person
    label = "Maine State Supplemental Income Program"
    unit = USD
    definition_period = MONTH
    defined_for = "me_ssp_eligible"
    reference = (
        "https://www.maine.gov/sos/sites/maine.gov.sos/files/inline-files/144c332-2025-101%20%28AMD%29_0.docx",
        "https://www.maine.gov/sos/sites/maine.gov.sos/files/content/assets/144c332-appendices-charts.docx",
        "https://legislature.maine.gov/statutes/22/title22sec3271.html",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/me.html",
    )

    def formula(person, period, parameters):
        return where(
            _couple_rate_applies(person, period),
            person("me_ssp_couple", period),
            person("me_ssp_individual", period),
        )
