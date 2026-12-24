from policyengine_us.model_api import *


class is_lifeline_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Lifeline"
    documentation = "Eligible for Lifeline phone or broadband subsidy"
    definition_period = YEAR
    reference = [
        # 47 CFR 54.409(a): income and program-based qualification.
        "https://www.law.cornell.edu/cfr/text/47/54.409#a",
        # 47 CFR 54.409(b): Tribal-specific programs add to the routes in (a).
        "https://www.law.cornell.edu/cfr/text/47/54.409#b",
    ]

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.fcc.lifeline
        household = spm_unit.household
        is_on_tribal_land = household("is_on_tribal_land", period)
        # 47 CFR 54.409(a)(2) asks which benefits the household receives. The sign-up
        # month is not an input, so any month counts. A subscriber must report losing
        # the benefit (54.410(d)(3)(ii)), but the discount here runs all year.
        non_tribal_lifeline_programs = any_month(
            spm_unit, period, p.categorical_eligibility
        )
        tribal_lifeline_programs = any_month(
            spm_unit, period, p.tribal_categorical_eligibility
        )
        # 47 CFR 54.409(b): households on Tribal lands qualify through the
        # standard programs in (a) or through the Tribal-specific programs.
        categorically_eligible = non_tribal_lifeline_programs | (
            is_on_tribal_land & tribal_lifeline_programs
        )
        # Use the new unified income eligibility variable
        income_eligible = spm_unit("is_lifeline_income_eligible", period)
        return categorically_eligible | income_eligible
