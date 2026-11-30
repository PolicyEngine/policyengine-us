from policyengine_us.model_api import *


def _matched_credit(tax_unit, period, rates):
    taxable_income = tax_unit("nj_taxable_income", period)
    federal_cdcc = tax_unit("cdcc", period)
    return federal_cdcc * rates.calc(taxable_income, right=True)


class nj_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey CDCC"
    documentation = "New Jersey Child and Dependent Care Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://pub.njleg.gov/bills/2018/PL18/45_.PDF#page=5",
        "https://pub.njleg.gov/bills/2020/PL21/308_.PDF#page=1",
    )
    defined_for = StateCode.NJ

    def formula_2018(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.credits.cdcc
        credit = _matched_credit(tax_unit, period, p.rate)

        # Worksheet J caps the full-year credit before proration.
        maximum = where(
            tax_unit("nj_cdcc_qualifying_individuals", period) >= 2,
            p.maximum.two_or_more_qualifying_individuals,
            p.maximum.one_qualifying_individual,
        )
        months = tax_unit("nj_cdcc_residency_months", period)
        return min_(credit, maximum) * (months / MONTHS_IN_YEAR)

    def formula_2021(tax_unit, period, parameters):
        rates = parameters(period).gov.states.nj.tax.income.credits.cdcc.rate
        credit = _matched_credit(tax_unit, period, rates)
        months = tax_unit("nj_cdcc_residency_months", period)
        return credit * (months / MONTHS_IN_YEAR)
