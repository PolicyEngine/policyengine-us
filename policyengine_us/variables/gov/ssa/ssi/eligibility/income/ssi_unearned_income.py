from policyengine_us.model_api import *


class ssi_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "SSI unearned income"
    unit = USD
    definition_period = YEAR

    # 20 CFR 416.1121 lists the sources and 416.1124(c)(22) excludes interest
    # and dividends from countable resources.
    adds = "gov.ssa.ssi.income.sources.unearned"
    subtracts = "gov.ssa.ssi.income.exclusions.unearned_sources"
