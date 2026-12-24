from policyengine_us.model_api import *


class is_pa_ssp_only_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for the optional Pennsylvania SSP-only Medicaid group"
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/docs/publications/documents/2023-medicaid-state-plan/0010%20Attach.%202.2A.pdf#page=21",
        "https://www.law.cornell.edu/cfr/text/42/435.232",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dhs.ssp
        if not p.medicaid_covers_ssp_only:
            return False
        receives_ssi = (person("ssi", period) > 0) | (
            add(person, period, ["receives_ssi"]) > 0
        )
        # Test gross income before the SSI exclusions. Both sources are
        # annual in the model, so use their monthly equivalent.
        gross = add(person, period, ["ssi_earned_income", "ssi_gross_unearned_income"])
        monthly_gross = np.round(gross / MONTHS_IN_YEAR, 2)
        limit = (
            parameters(period).gov.ssa.ssi.amount.individual
            * p.medicaid_gross_income_limit_rate
        )
        return (
            ~receives_ssi
            & (monthly_gross <= limit)
            & (add(person, period, ["pa_ssp"]) > 0)
        )
