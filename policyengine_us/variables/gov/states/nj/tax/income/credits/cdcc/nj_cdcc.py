from policyengine_us.model_api import *


def _matched_credit(tax_unit, period, rates):
    # The resident return's taxable income sets the match rate.
    federal_cdcc = max_(tax_unit("cdcc", period), 0)
    taxable_income = tax_unit("nj_taxable_income", period)
    return federal_cdcc * rates.calc(taxable_income, right=True)


def _residency_months(tax_unit, period):
    return np.clip(tax_unit("nj_cdcc_residency_months", period), 0, MONTHS_IN_YEAR)


class nj_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey CDCC"
    documentation = "New Jersey Child and Dependent Care Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.state.nj.us/treasury/taxation/pdf/current/1040i.pdf#page=45",
        "https://pub.njleg.state.nj.us/Bills/2018/PL18/45_.HTM",
        "https://pub.njleg.state.nj.us/Bills/2020/PL21/308_.HTM",
    )
    defined_for = StateCode.NJ

    def formula_2018(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.credits.cdcc
        credit = _matched_credit(tax_unit, period, p.rate)
        # A federal credit implies at least one qualifying individual.
        qualifying_individuals = max_(
            tax_unit("nj_cdcc_qualifying_individuals", period), 1
        )
        maximum = p.max_amount.calc(qualifying_individuals)
        # Worksheet J caps the full-year credit before proration.
        return min_(credit, maximum) * (
            _residency_months(tax_unit, period) / MONTHS_IN_YEAR
        )

    def formula_2021(tax_unit, period, parameters):
        rates = parameters(period).gov.states.nj.tax.income.credits.cdcc.rate
        credit = _matched_credit(tax_unit, period, rates)
        return credit * (_residency_months(tax_unit, period) / MONTHS_IN_YEAR)

    def formula_2022(tax_unit, period, parameters):
        rates = parameters(period).gov.states.nj.tax.income.credits.cdcc.rate
        months = _residency_months(tax_unit, period)
        full_year_income = tax_unit("nj_cdcc_full_year_taxable_income", period)
        eligible = (months == MONTHS_IN_YEAR) | (
            rates.calc(full_year_income, right=True) > 0
        )
        credit = _matched_credit(tax_unit, period, rates)
        return eligible * credit * (months / MONTHS_IN_YEAR)
