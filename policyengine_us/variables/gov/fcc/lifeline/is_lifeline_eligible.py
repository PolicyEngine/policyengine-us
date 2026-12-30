from policyengine_us.model_api import *


class is_lifeline_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Lifeline"
    documentation = "Eligible for Lifeline phone or broadband subsidy"
    definition_period = YEAR
    reference = [
        # 47 CFR 54.409(a): income and program-based qualification.
        "https://www.govinfo.gov/content/pkg/CFR-2015-title47-vol3/pdf/CFR-2015-title47-vol3-sec54-409.pdf",
        "https://www.law.cornell.edu/cfr/text/47/54.409#a",
        "https://code.dccouncil.gov/us/dc/council/laws/26-189",
        # 47 CFR 54.409(b): Tribal-specific programs add to the routes in (a).
        "https://www.law.cornell.edu/cfr/text/47/54.409#b",
    ]

    def formula(spm_unit, period, parameters):
        categorically_eligible = spm_unit("is_lifeline_categorically_eligible", period)
        income_eligible = spm_unit("is_lifeline_income_eligible", period)
        return categorically_eligible | income_eligible
