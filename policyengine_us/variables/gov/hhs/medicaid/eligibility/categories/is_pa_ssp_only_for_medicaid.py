from policyengine_us.model_api import *


def pa_ssp_only_gross_income_eligible(person, period, parameters):
    """Whether Medicaid covers the supplement-only group in the year and the
    person's own gross income is within the group's limit."""
    p = parameters(period).gov.states.pa.dhs.ssp
    # Test gross income before the SSI exclusions. Both sources are
    # annual in the model, so use their monthly equivalent.
    gross = add(person, period, ["ssi_earned_income", "ssi_gross_unearned_income"])
    monthly_gross = np.round(gross / MONTHS_IN_YEAR, 2)
    limit = (
        parameters(period).gov.ssa.ssi.amount.individual
        * p.medicaid_gross_income_limit_rate
    )
    return p.medicaid_covers_ssp_only & (monthly_gross <= limit)


class is_pa_ssp_only_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for the optional Pennsylvania SSP-only Medicaid group"
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = (
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter299/s299.36.html",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/docs/publications/documents/2023-medicaid-state-plan/0010%20Attach.%202.2A.pdf#page=21",
        "https://www.law.cornell.edu/cfr/text/42/435.232",
    )

    def formula(person, period, parameters):
        receives_ssi = any_month(person, period, ["ssi", "receives_ssi"])
        payable = any_month(person, period, ["is_pa_ssp_payable_for_medicaid"])
        return (
            pa_ssp_only_gross_income_eligible(person, period, parameters)
            & ~receives_ssi
            & payable
        )
