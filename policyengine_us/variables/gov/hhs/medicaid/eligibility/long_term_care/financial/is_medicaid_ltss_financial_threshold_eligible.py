from policyengine_us.model_api import *


class is_medicaid_ltss_financial_threshold_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets modeled Medicaid LTSS financial thresholds"
    definition_period = MONTH
    documentation = (
        "is_medicaid_ltss_financial_threshold_eligible models selected state "
        "and waiver financial thresholds only. It does not determine actual "
        "Medicaid LTSS eligibility, service entitlement, or benefit amount."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.236",
        "https://www.law.cornell.edu/uscode/text/42/1396p",
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
    )

    def formula_2026_01_01(person, period, parameters):
        pathway = person("medicaid_ltss_financial_pathway", period)
        pathways = pathway.possible_values
        inc_ok = person("is_medicaid_ltss_income_eligible", period)
        res_ok = person("medicaid_ltss_csra_resource_eligible", period)
        he_ok = person("medicaid_ltss_home_equity_eligible", period)
        # 42 C.F.R. § 435.926(d) & MO DSS § 0815.030.20: an ordinary increase
        # in countable resources during an established 12-month continuous
        # eligibility period for a child under 19 cannot terminate protected
        # Medicaid eligibility (home-equity statutory bar still applies).
        state = person.household("state_code", period)
        if np.any(state == state.possible_values.MO):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.is_medicaid_ltss_income_eligible import (
                mo_child_has_active_cec,
            )

            mo_cec_prot = mo_child_has_active_cec(person, period, parameters)
            res_ok = res_ok | mo_cec_prot
        return (pathway != pathways.UNMODELED) & inc_ok & res_ok & he_ok
