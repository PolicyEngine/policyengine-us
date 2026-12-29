from policyengine_us.model_api import *


class mt_agi_joint(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana AGI for joint filers (tax unit level)"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    documentation = "Montana AGI calculated at tax unit level for joint filers, pooling income and subtractions before applying them"

    def formula(tax_unit, period, parameters):
        # Pool federal AGI at tax unit level
        agi = add(tax_unit, period, ["adjusted_gross_income_person"])

        # Pool Montana additions and subtractions over the head and spouse.
        # This allows the spouse's subtractions to offset the head's income.
        # A dependent's income is not on the return (adjusted_gross_income_person
        # is zero for dependents), so neither are the dependent's Montana
        # additions and subtractions.
        person = tax_unit.members
        on_return = person("is_tax_unit_head_or_spouse", period)
        additions = tax_unit.sum(person("mt_additions", period) * on_return)
        subtractions = tax_unit.sum(person("mt_subtractions", period) * on_return)
        subtraction_list = parameters(period).gov.states.mt.tax.income.subtractions
        if "mt_tuition_subtraction_person" in subtraction_list.subtractions:
            # The return's tuition subtraction replaces the per-spouse amounts,
            # since a joint return caps the spouses' combined contributions
            # (MCA 15-30-2120(5)(a); before 2025, through the spouses'
            # election to treat half of the total as made by each spouse).
            subtractions = (
                subtractions
                + tax_unit("mt_tuition_subtraction", period)
                - tax_unit.sum(
                    person("mt_tuition_subtraction_person", period) * on_return
                )
            )
        # A joint return claims the partial pension, annuity, and IRA income
        # exemption once, reduced by the joint federal AGI.
        subtractions += tax_unit("mt_pension_exemption_joint", period)

        # Apply pooled subtractions to pooled income
        reduced_agi = max_(agi + additions - subtractions, 0)

        # Montana taxable social security benefits can be either addition or subtraction
        # if mt_taxable_social_security - taxable_social_security > 0, then addition, else subtraction

        p = parameters(period).gov.states.mt.tax.income.social_security
        if p.applies:
            # 2023 and before: apply lines 21-24 adjustment for social security
            taxable_ss = add(tax_unit, period, ["taxable_social_security"])
            mt_taxable_ss = tax_unit("mt_taxable_social_security_joint", period)
            adjusted_mt_ss_difference = mt_taxable_ss - taxable_ss
            tax_unit_mt_agi = max_(reduced_agi + adjusted_mt_ss_difference, 0)
        else:
            # 2024 and after: no longer apply the social security adjustment
            tax_unit_mt_agi = reduced_agi

        return tax_unit_mt_agi
