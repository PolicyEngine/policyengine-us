from policyengine_us.model_api import *


class medicaid_magi_person(Variable):
    value_type = float
    entity = Person
    label = "Person-level Medicaid MAGI"
    unit = USD
    documentation = (
        "Each person's MAGI-based income: their Medicaid AGI plus the MAGI "
        "additions. A person-level addition, such as tax-exempt interest, is "
        "the person's own; an addition recorded only for the tax unit is "
        "divided equally between the head and spouse. Dependents keep their "
        "own Social Security and railroad benefits. The head's and "
        "spouse's amounts add up to their return's MAGI before any floor. "
        "This amount is not floored at zero, so one household member's loss "
        "offsets the others' income in medicaid_household_income, which "
        "floors the household's total."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_14_G",
        "https://www.law.cornell.edu/uscode/text/26/36B#d_2",
        "https://www.law.cornell.edu/cfr/text/42/435.603#e",
    )

    def formula(person, period, parameters):
        agi = person("medicaid_adjusted_gross_income_person", period)
        additions = parameters(period).gov.hhs.medicaid.income.modification
        total = agi
        dependent = person("is_tax_unit_dependent", period)
        social_security = person("social_security", period)
        for addition in additions:
            variable = person.entity.get_variable(addition, check_existence=True)
            if addition == "tax_exempt_social_security":
                dependent_benefits = where(dependent, social_security, 0)
                dependent_taxable = person("dependent_taxable_social_security", period)
                filer_amount = person.tax_unit(addition, period) - person.tax_unit.sum(
                    dependent_benefits
                )
                total = (
                    total
                    + max_(0, dependent_benefits - dependent_taxable)
                    + filer_amount * filer_share(person, period, 0 * filer_amount)
                )
            elif addition == "tax_exempt_railroad_social_security_equivalent_benefits":
                taxable = where(
                    dependent,
                    person(
                        "dependent_taxable_railroad_social_security_equivalent_benefits",
                        period,
                    ),
                    person(
                        "taxable_railroad_social_security_equivalent_benefits", period
                    ),
                )
                railroad = person(
                    "railroad_social_security_equivalent_benefits", period
                )
                # Apply the repayment limit separately to each dependent's
                # return. The tax unit add-back reconciles the filers' amount.
                own_amount = (
                    where(
                        dependent, max_(railroad, -max_(0, social_security)), railroad
                    )
                    - taxable
                )
                # Reconcile any tax-unit input with the amounts on the
                # filers' returns while keeping each dependent's own amount.
                filer_amount = person.tax_unit.sum(where(dependent, 0, own_amount))
                unallocated = person.tax_unit(addition, period) - filer_amount
                total = (
                    total
                    + own_amount
                    + unallocated
                    * filer_share(person, period, np.zeros_like(own_amount))
                )
            elif variable.entity.is_person:
                total = total + person(addition, period)
            else:
                amount = person.tax_unit(addition, period)
                total = total + amount * filer_share(person, period, 0 * amount)
        return total
