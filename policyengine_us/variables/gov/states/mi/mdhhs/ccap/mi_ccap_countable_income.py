from policyengine_us.model_api import *


class mi_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Michigan CDC countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/503.pdf#page=31",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/504.pdf#page=1",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/502.pdf#page=3",
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/500.pdf#page=3",
    )

    # BEM 500/502/503/504: counts gross monthly income of the program group. We
    # don't track each adult's relationship to the child at the moment, so all
    # program group income is counted.
    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.ccap.income.countable_income
        person = spm_unit.members
        loss_limited_sources = p.loss_limited_sources
        countable_income = 0
        for source in p.sources:
            income = person(source, period)
            countable = where(source in loss_limited_sources, max_(income, 0), income)
            countable_income = countable_income + spm_unit.sum(countable)
        return countable_income
