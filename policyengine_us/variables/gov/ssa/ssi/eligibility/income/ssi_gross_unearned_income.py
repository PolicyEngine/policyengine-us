from policyengine_us.model_api import *


class ssi_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "SSI unearned income before excluded sources"
    unit = USD
    definition_period = YEAR
    documentation = "Unearned income from the SSI sources, including the sources that SSI excludes: interest and dividends since July 2004. Programs that count those sources read this instead of ssi_unearned_income."
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1121",
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(c)(22)",
    )

    def formula(person, period, parameters):
        excluded = parameters(period).gov.ssa.ssi.income.exclusions.unearned_sources
        return add(person, period, ["ssi_unearned_income", *excluded])
