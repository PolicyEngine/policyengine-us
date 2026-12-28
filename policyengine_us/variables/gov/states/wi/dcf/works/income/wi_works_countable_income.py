from policyengine_us.model_api import *


class wi_works_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wisconsin Works countable income"
    unit = USD
    documentation = (
        "Counts income of the modeled W-2 group and disregards dependent "
        "children's earnings and SSI."
    )
    definition_period = MONTH
    reference = (
        "https://docs.legis.wisconsin.gov/document/statutes/49.141(1)(c)",
        "https://docs.legis.wisconsin.gov/document/statutes/49.145(3)(b)1.",
        # PDF pages 134, 138-139
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/assets/pdf/W2ManualRelease2602.pdf#page=134",
    )
    defined_for = StateCode.WI

    def formula(spm_unit, period, parameters):
        # The federal TANF income-source lists start in July 2010. Before that,
        # count only entered amounts.
        person = spm_unit.members
        income = person.filled_array(0.0)
        if has_input_for_period(person.simulation, "tanf_gross_earned_income", period):
            income = income + person("tanf_gross_earned_income", period)
        if has_input_for_period(
            person.simulation, "tanf_gross_unearned_income", period
        ):
            # The unearned total includes child support, which doesn't count.
            unearned = person("tanf_gross_unearned_income", period)
            income = income + unearned - person("child_support_received", period)
        return spm_unit.sum(income)

    def formula_2010_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        member = person("wi_works_group_member", year)
        dependent_child = person("wi_works_dependent_child", year)

        earnings = person("tanf_gross_earned_income", period)
        ssi = person("ssi", period)
        adult = person("is_adult", year)
        unearned = person("tanf_gross_unearned_income", period)
        # The federal TANF unearned-income total includes regular child support.
        child_support = person("child_support_received", period)
        return spm_unit.sum(
            where(member & ~dependent_child, earnings, 0)
            + where(member & adult & ~dependent_child, ssi, 0)
            + where(member, unearned - child_support, 0)
        )
