from policyengine_us.model_api import *


class received_federal_free_lunch(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Reported federal free school lunch receipt"
    documentation = (
        "A member received free lunch through the federal National School "
        "Lunch Program. A false or missing report leaves modeled participation "
        "unchanged. Excludes reduced-price lunch, state-only support and breakfast."
    )
    reference = "https://www.govinfo.gov/content/pkg/CFR-2015-title47-vol3/pdf/CFR-2015-title47-vol3-sec54-409.pdf"
