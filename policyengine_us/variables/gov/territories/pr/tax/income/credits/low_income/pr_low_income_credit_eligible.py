from policyengine_us.model_api import *


class pr_low_income_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible unit for the Puerto Rico low income credit"
    definition_period = YEAR
    reference = (
        # P.R. Laws tit. 13, § 30212(a) (Internal Revenue Code Section 1052.02(a))
        "https://law.justia.com/codes/puerto-rico/title-thirteen/subtitle-17/part-ii/chapter-1007/subchapter-b/30212/",
        # Form 481.10, lines H.1 and I.1
        "https://hacienda.pr.gov/sites/default/files/documentos/481.10_2025_informative.pdf#page=4",
    )
    defined_for = "pr_low_income_credit_eligible_people"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.territories.pr.tax.income.credits.low_income
        person = tax_unit.members
        head = person("is_tax_unit_head", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        gross_income = person("pr_gross_income_person", period)

        # Line I.1 counts both spouses' income even when only one claims
        # the credit. Spouses filing separately each head their own tax unit.
        marital_unit = person.marital_unit
        spouse_in_other_unit = (
            head & (marital_unit.nb_persons() == 2) & (marital_unit.sum(head) == 2)
        )
        married = tax_unit("tax_unit_married", period) | tax_unit.any(
            spouse_in_other_unit
        )
        income = tax_unit.sum(
            where(
                spouse_in_other_unit,
                marital_unit.sum(gross_income),
                head_or_spouse * gross_income,
            )
        )
        income_limit = p.income_limit.calc(married.astype(int))
        return income <= income_limit
