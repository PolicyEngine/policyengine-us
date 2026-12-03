from policyengine_us.model_api import *


class medicaid_senior_or_disabled_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Unearned income under Medicaid's rules for aged, blind, or disabled people"
    unit = USD
    definition_period = YEAR
    documentation = "A person's own unearned income from the SSI sources. A Section 209(b) state keeps the interest and dividends that SSI excludes; every other state follows SSI."
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.121",
        "https://www.law.cornell.edu/cfr/text/42/435.601",
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(c)(22)",
    )

    def formula(person, period, parameters):
        # SSI's methods apply (42 CFR 435.601(b)), so SSI's exclusion of
        # interest and dividends does too. A 209(b) state may use criteria
        # more restrictive than SSI's (42 CFR 435.121), and Connecticut,
        # Hawaii, and New Hampshire count this income, so those states read
        # the amount before SSI's exclusion.
        # NOTE: this treats the eight 209(b) states alike. Which of them
        # follow SSI's exclusion is not settled here.
        state = person.household("state_code_str", period)
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.ssi_recipient.classification
        return where(
            p.section_209b[state].astype(bool),
            person("ssi_gross_unearned_income", period),
            person("ssi_unearned_income", period),
        )
