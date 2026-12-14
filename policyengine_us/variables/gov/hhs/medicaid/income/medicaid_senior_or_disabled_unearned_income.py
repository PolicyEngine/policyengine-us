from policyengine_us.model_api import *


class medicaid_senior_or_disabled_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Unearned income under Medicaid's rules for aged, blind, or disabled people"
    unit = USD
    definition_period = YEAR
    documentation = "A person's own unearned income from the SSI sources. A state whose rules count the interest and dividends that SSI excludes reads them here; every other state follows SSI."
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.121",
        "https://www.ecfr.gov/current/title-42/section-435.601",
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(c)(22)",
    )

    def formula(person, period, parameters):
        # SSI's methods apply (42 CFR 435.601(b)) unless the state's own rules
        # count more income, as a 209(b) state's may (42 CFR 435.121).
        state = person.household("state_code_str", period)
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income
        counts_interest_and_dividends = p.counts_interest_and_dividends[state].astype(
            bool
        )
        return where(
            counts_interest_and_dividends,
            person("ssi_gross_unearned_income", period),
            person("ssi_unearned_income", period),
        )
