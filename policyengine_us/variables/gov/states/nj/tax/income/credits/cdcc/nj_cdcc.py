from policyengine_us.model_api import *


def _matched_credit(tax_unit, period, rates, taxable_income):
    federal_cdcc = max_(tax_unit("cdcc", period), 0)
    return federal_cdcc * rates.calc(taxable_income, right=True)


def _residency_months(tax_unit, period):
    return np.clip(tax_unit("nj_cdcc_residency_months", period), 0, MONTHS_IN_YEAR)


def historical_cdcc(tax_unit, period, p, taxable_income):
    credit = _matched_credit(tax_unit, period, p.rate, taxable_income)

    # Worksheet J caps the full-year credit before proration.
    maximum = where(
        tax_unit("nj_cdcc_qualifying_individuals", period) >= 2,
        p.maximum.two_or_more_qualifying_individuals,
        p.maximum.one_qualifying_individual,
    )
    return min_(credit, maximum) * (
        _residency_months(tax_unit, period) / MONTHS_IN_YEAR
    )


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
        taxable_income = tax_unit("nj_taxable_income", period)
        return historical_cdcc(tax_unit, period, p, taxable_income)

    def formula_2021(tax_unit, period, parameters):
        rates = parameters(period).gov.states.nj.tax.income.credits.cdcc.rate
        taxable_income = tax_unit("nj_taxable_income", period)
        credit = _matched_credit(tax_unit, period, rates, taxable_income)
        return credit * (_residency_months(tax_unit, period) / MONTHS_IN_YEAR)

    def formula_2022(tax_unit, period, parameters):
        rates = parameters(period).gov.states.nj.tax.income.credits.cdcc.rate
        taxable_income = tax_unit("nj_taxable_income", period)
        months = _residency_months(tax_unit, period)
        full_year_income = tax_unit("nj_cdcc_full_year_taxable_income", period)
        # Worksheet J uses the resident return to set the match rate.
        eligible = (months == MONTHS_IN_YEAR) | (
            rates.calc(full_year_income, right=True) > 0
        )
        credit = _matched_credit(tax_unit, period, rates, taxable_income)
        return eligible * credit * (months / MONTHS_IN_YEAR)
