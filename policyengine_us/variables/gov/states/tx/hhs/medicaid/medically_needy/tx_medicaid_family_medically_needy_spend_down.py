from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class tx_medicaid_family_medically_needy_spend_down(Variable):
    value_type = float
    entity = Person
    label = "Texas medically needy monthly family spend down before medical bills"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-823",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-1113",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-130-medical-programs",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-1110-medical-information",
    )

    def formula(person, period, parameters):
        tx = parameters(period).gov.states.tx.hhs.medicaid
        p = tx.medically_needy.income_limit
        # The C-131.2 columns share a family-size axis and MAGI disregard.
        shared = tx.parent.income_limit
        size = person("medicaid_household_size", period.this_year)
        listed = min_(size, shared.max_household_size).astype(int)
        extra = size - listed
        standard = p.amount[listed] + extra * p.additional_person

        # C-131.4 is reproduced by rounding the monthly guideline up
        # before applying five percent. Extend the last row by the separately
        # rounded per-person increment in the published chart.
        state_group = person.household("state_group_str", period.this_year)
        lag = period.start.month < p.guideline_update_month
        base = fpg(listed, state_group, period, parameters, year_lag=lag)
        next_size = fpg(listed + 1, state_group, period, parameters, year_lag=lag)
        monthly_fpl = np.ceil(base / MONTHS_IN_YEAR) + extra * np.ceil(
            (next_size - base) / MONTHS_IN_YEAR
        )
        disregard = monthly_fpl * shared.fpl_disregard
        income = person("tx_medicaid_family_medically_needy_income", period)
        return max_(np.round(income - standard - disregard, 2), 0)
