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

    # BEM 500/502/503/504: count gross monthly income of the BEM 205 group.
    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.ccap.income.countable_income
        person = spm_unit.members
        outside = person("mi_ccap_is_outside_program_group", period)
        loss_limited_sources = p.loss_limited_sources
        countable_income = 0
        for source in p.sources:
            income = person(source, period)
            countable = where(source in loss_limited_sources, max_(income, 0), income)
            countable_income = countable_income + spm_unit.sum(
                where(outside, 0, countable)
            )
        return countable_income
