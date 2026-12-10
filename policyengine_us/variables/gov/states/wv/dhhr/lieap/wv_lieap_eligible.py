from policyengine_us.model_api import *


class wv_lieap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for West Virginia regular heating LIEAP"
    definition_period = YEAR
    defined_for = StateCode.WV
    reference = (
        # PDF pages 1732,1735-1738
        "https://web.archive.org/web/20260302130424/https://bfa.wv.gov/media/39948/download?inline#page=1732",
        # PDF pages 1726,1730-1733
        "https://web.archive.org/web/20261023203756/https://bfa.wv.gov/media/40005/download?inline#page=1726",
    )

    def formula(spm_unit, period, parameters):
        income_eligible = spm_unit("wv_lieap_income_eligible", period)
        # Section 21.3.1.C requires vulnerability to the cost of home heating:
        # the household pays its primary heating cost apart from the rent, or
        # as a stated charge in it. Existing heating-cost facts approximate
        # that obligation; designated rent charges and some dwelling facts
        # remain unobserved, so those households set has_heating_expense
        # directly.
        pays_for_heat = spm_unit("has_heating_expense", period)
        return income_eligible & pays_for_heat
