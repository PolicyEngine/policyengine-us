from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dcyf.eceap.wa_eceap_care_arrangement import (
    WAECEAPCareArrangement,
)
from policyengine_us.variables.gov.states.wa.dcyf.eceap.wa_eceap_income_eligible import (
    eceap_income_at_or_below,
    eceap_income_and_basis,
)


class wa_eceap_risk_factor_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Risk-factor eligible for Washington ECEAP"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.512",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.505",
        "https://lawfilesext.leg.wa.gov/biennium/2025-26/Pdf/Bills/Session%20Laws/House/1351-S.SL.pdf#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wa.dcyf.eceap
        # The risk-factor pathway (RCW 43.216.512) expires 2030-08-01, when
        # the standard threshold rises to 50% SMI and the pathway becomes
        # redundant.
        if not p.income.risk_factor_pathway.in_effect:
            return False

        income, basis, has_exact_income = eceap_income_and_basis(
            person, period, parameters, p.uses_fpg
        )
        # The risk-factor band starts above the standard income limit.
        # Candidate: us-wa:eceap-2024-25-income-basis
        if p.uses_fpg:
            lower_rate = p.income.fpg_rate
            upper_rate = p.income.risk_factor_pathway.fpg_rate
        else:
            lower_rate = p.income.smi_rate
            upper_rate = p.income.risk_factor_pathway.smi_rate
        above_lower_bound = ~eceap_income_at_or_below(
            income, basis * lower_rate, has_exact_income
        )
        at_or_below_upper_bound = eceap_income_at_or_below(
            income, basis * upper_rate, has_exact_income
        )

        age_eligible = person("wa_eceap_age_eligible", period)
        categorically_eligible = person("wa_eceap_categorically_eligible", period)
        care = person("wa_eceap_care_arrangement", period)
        unspecified_care = care == WAECEAPCareArrangement.UNSPECIFIED
        child_welfare_involvement = (
            (~unspecified_care & (care != WAECEAPCareArrangement.NONE))
            | (unspecified_care & person("is_in_foster_care", period))
            | person("was_in_foster_care", period.this_year)
        )
        documented_factor = person("wa_eceap_has_documented_priority_factor", period)
        # The historical FPG statute expressly includes developmental delay
        # short of special-education eligibility. In SMI months use the more
        # specific DCYF screening or diagnosis criterion via the direct input.
        historical_developmental_delay = p.uses_fpg & person(
            "has_developmental_delay", period.this_year
        )
        has_risk_factor = (
            child_welfare_involvement
            | documented_factor
            | historical_developmental_delay
        )

        return (
            age_eligible
            & ~categorically_eligible
            & above_lower_bound
            & at_or_below_upper_bound
            & has_risk_factor
        )
