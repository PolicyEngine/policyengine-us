from policyengine_us.model_api import *


class az_tanf_child_only_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Arizona TANF child applying through a nonapplying relative"
    documentation = "Mark each child for whom a nonparent relative seeks assistance only for the child."
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"

    def formula(person, period, parameters):
        return person.filled_array(False)


class az_tanf_kinship_foster_child(Variable):
    value_type = bool
    entity = Person
    label = "Arizona TANF child in a qualifying kinship foster placement"
    documentation = "Mark children in state custody placed with a nonapplying relative under A.R.S. § 46-292(R)."
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"

    def formula(person, period, parameters):
        return person.filled_array(False)


class az_tanf_child_only_payment_member(Variable):
    value_type = bool
    entity = Person
    label = "Child included in an Arizona TANF child-only grant"
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"

    def formula_1997_08_01(person, period, parameters):
        return (
            (
                person("az_tanf_child_only_applicant", period)
                | person("az_tanf_kinship_foster_child", period)
            )
            & person("az_tanf_dependent_child", period)
            & person("az_tanf_immigration_eligible", period)
        )


class az_tanf_unearned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Arizona TANF unearned income per person"
    unit = USD
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"

    def formula(person, period, parameters):
        sources = parameters(period).gov.hhs.tanf.cash.income.sources
        if getattr(sources, "unearned", None) is None:
            # R6-12-501 counts available unearned income.
            sources = parameters("2010-07-01").gov.hhs.tanf.cash.income.sources
            return add(person, period, sources.unearned)
        return person("tanf_gross_unearned_income", period)


class az_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        children = person("az_tanf_child_only_payment_member", period)
        unearned = person("az_tanf_unearned_income_person", period)
        counted = where(
            spm_unit.any(children),
            spm_unit.sum(unearned * children),
            spm_unit.sum(unearned),
        )
        return spm_unit("az_tanf_countable_earned_income", period) + counted
