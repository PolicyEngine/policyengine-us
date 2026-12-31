from policyengine_us.model_api import *


class pell_grant_simplified_formula_applies(Variable):
    value_type = bool
    entity = Person
    label = "Use Pell Grant simplified formula"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/20/1087ss#b_2",
        "https://fsapartners.ed.gov/sites/default/files/2021-08/2223EFCFormulaGuide.pdf#page=4",
        "https://fsapartners.ed.gov/sites/default/files/2022-08/2324EFCFormulaGuide.pdf#page=4",
    )

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        head_income = tax_unit("pell_grant_primary_income", period)
        p = parameters(period).gov.ed.pell_grant.efc.simplified
        # The EFC formula's total income line is a whole dollar.
        income_eligible = np.floor(head_income + 0.5) < p.income_limit
        # 20 U.S.C. 1087ss(b), as it reads today, counts a benefit received "at
        # any time during the previous 24-month period". This reads any month of
        # one year. The 2022-23 guide gives the rule and income limit used here.
        has_benefits = any_month(tax_unit, period, p.benefits)
        # A family without a benefit qualifies if the filers' return has no
        # Schedule 1, apart from a few items such as unemployment compensation.
        schedule_1_income = sum(
            np.abs(tax_unit_non_dep_add(tax_unit, period, [source]))
            for source in p.schedule_1_income
        )
        qualifies = has_benefits | (schedule_1_income == 0)
        return income_eligible & qualifies & p.applies
