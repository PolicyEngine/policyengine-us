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
        "divided equally between the head and spouse. Social Security "
        "benefits stay with the filer who receives them (with any unallocated "
        "tax-unit residual split equally), so changes in federal Social "
        "Security taxability do not shift Medicaid MAGI between spouses. "
        "The Alaska dividend paid with taxable energy relief follows the "
        "receipt-month rule in medicaid_adjusted_gross_income_person. "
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
                    # and attribute each filer's own Social Security directly,
                    # splitting only any unallocated tax-unit residual equally.
                    taxable = where(
                        share > 0, max_(0, person("taxable_social_security", period)), 0
                    )
                    total = total - taxable
                    total_ss = amount + person.tax_unit.sum(taxable)
                    own_ss = where(
                        share > 0, max_(0, person("social_security", period)), 0
                    )
                    filers_own_ss = person.tax_unit.sum(own_ss)
                    allocated = where(
                        filers_own_ss > 0,
                        where(
                            total_ss < filers_own_ss,
                            own_ss
                            * (total_ss / where(filers_own_ss > 0, filers_own_ss, 1)),
                            own_ss + max_(0, total_ss - filers_own_ss) * share,
                        ),
                        total_ss * share,
                    )
                    total = total + allocated
                else:
                    total = total + amount * share
        return total
