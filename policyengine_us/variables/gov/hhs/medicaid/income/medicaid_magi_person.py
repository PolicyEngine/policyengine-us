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
        "divided equally between the head and spouse. Both parts of Social "
        "Security use the same shares. The Alaska dividend paid with taxable "
        "energy relief follows the receipt-month rule in "
        "medicaid_adjusted_gross_income_person. "
        "This amount is not floored at zero, so one household member's loss "
        "offsets the others' income in medicaid_household_income, which "
        "floors the household's total."
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/link/uscode/42/1396a",
        "https://www.govinfo.gov/link/uscode/26/36B",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(e)",
    )

    def formula(person, period, parameters):
        agi = person("medicaid_adjusted_gross_income_person", period)
        gov = parameters(period).gov
        additions = gov.hhs.medicaid.income.modification
        sources = gov.irs.gross_income.sources
        total = agi
        for addition in additions:
            variable = person.entity.get_variable(addition, check_existence=True)
            if variable.entity.is_person:
                total = total + person(addition, period)
            else:
                amount = person.tax_unit(addition, period)
                share = filer_share(person, period, 0 * amount)
                if (
                    addition == "tax_exempt_social_security"
                    and "taxable_social_security" in sources
                ):
                    # Remove the taxable amount already in each filer's AGI
                    # and divide both parts of the benefit on the same basis.
                    taxable = where(
                        share > 0, max_(0, person("taxable_social_security", period)), 0
                    )
                    total = total - taxable
                    amount = amount + person.tax_unit.sum(taxable)
                total = total + amount * share
        return total
