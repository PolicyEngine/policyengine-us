from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    magi_dependents,
)


class medicaid_magi_person(Variable):
    value_type = float
    entity = Person
    label = "Person-level Medicaid MAGI"
    unit = USD
    documentation = (
        "Person-level Medicaid AGI plus each person's MAGI additions. "
        "Filers share return amounts equally. Where tax roles agree, "
        "dependents keep their own untaxed Social Security. Only the "
        "household total is floored at zero."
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
        for addition in additions:
            variable = person.entity.get_variable(addition, check_existence=True)
            if variable.entity.is_person:
                total = total + person(addition, period)
            else:
                amount = person.tax_unit(addition, period)
                if addition == "tax_exempt_social_security":
                    dependent = magi_dependents(person, period)
                    # The return includes every dependent's gross benefits
                    # but subtracts taxable benefits only for the filers.
                    amount = amount - person.tax_unit.sum(
                        dependent * person("social_security", period)
                    )
                    total = total + where(
                        dependent,
                        person("dependent_tax_exempt_social_security", period),
                        0,
                    )
                total = total + amount * filer_share(person, period, 0 * amount)
        return total
