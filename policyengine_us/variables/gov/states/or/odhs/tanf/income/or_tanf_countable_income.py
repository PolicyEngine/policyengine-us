from policyengine_us.model_api import *


class or_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oregon TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-140-0010",
        "https://ch461rules.odhs.oregon.gov/rules/461-145-0080.pdf#page=2",
    )
    defined_for = StateCode.OR

    def formula(spm_unit, period, parameters):
        gross_earned = add(spm_unit, period, ["tanf_gross_earned_income"])
        person = spm_unit.members
        gross = person("tanf_gross_unearned_income", period)
        support = person("child_support_received", period)
        # Core fills missing rows with zero when another unit enters gross.
        # Recover those units' federal sums before removing negative support.
        if has_input_for_period(
            spm_unit.simulation, "tanf_gross_unearned_income", period
        ):
            supplied = spm_unit.any(gross != 0)
            sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
            calculated = add(person, period, sources)
            gross_unearned = where(
                supplied,
                spm_unit.sum(gross),
                spm_unit.sum(calculated + max_(-support, 0)),
            )
        else:
            gross_unearned = spm_unit.sum(gross + max_(-support, 0))
        child_support_disregard = spm_unit("or_tanf_child_support_disregard", period)
        countable_unearned = max_(gross_unearned - child_support_disregard, 0)
        return gross_earned + countable_unearned
