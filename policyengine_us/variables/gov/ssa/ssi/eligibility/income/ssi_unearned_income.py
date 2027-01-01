from policyengine_us.model_api import *


class ssi_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "SSI unearned income"
    unit = USD
    definition_period = YEAR

    # Gross income uses this list to avoid adding back a source twice.
    adds = "gov.ssa.ssi.income.sources.unearned"
    subtracts = ["ssi_excluded_veterans_benefits"]


class ssi_excluded_veterans_benefits(Variable):
    value_type = float
    entity = Person
    label = "VA payments excluded from SSI unearned income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0500830302",
        "https://secure.ssa.gov/poms.nsf/lnx/0500830308",
    )

    def formula(person, period, parameters):
        sources = parameters(period).gov.ssa.ssi.income.sources.unearned
        if "veterans_benefits" not in sources:
            return 0
        return min_(
            max_(person("veterans_benefits_not_income_for_ssi", period), 0),
            max_(person("veterans_benefits", period), 0),
        )
