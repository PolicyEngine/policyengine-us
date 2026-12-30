from policyengine_us.model_api import *


class medicaid_child_buy_in_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Countable monthly family income for child Medicaid buy-in"
    unit = USD
    documentation = (
        "Report Iowa MKSN and North Dakota net budgets after applicable income "
        "exclusions and deductions. Negative means unknown. Colorado uses an SSI "
        "deeming estimate for children below the parental deeming age unless the "
        "actual state budget is provided. Texas takes the final exclusion after "
        "sibling allocations."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-111",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-6300-eligibility-income-budgeting",
    )

    def formula_2026(person, period, parameters):
        state = person.household("state_code_str", period.this_year)
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.child_buy_in
        income = person.filled_array(-1.0)
        if ((state == "LA") | (state == "TX")).any():
            gross = person("medicaid_child_buy_in_gross_income", period)
            income = where(state == "LA", gross, income)
            net = max_(gross - p.TX.exclusion, 0) * p.TX.counted_share
            income = where(state == "TX", net, income)
        if (state == "CO").any():
            young = person("monthly_age", period) < p.CO.deeming_age
            income = where(
                (state == "CO") & young,
                person("ssi_countable_income_monthly", period),
                income,
            )
        return income
