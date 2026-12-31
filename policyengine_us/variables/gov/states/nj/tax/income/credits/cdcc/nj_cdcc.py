from policyengine_us.model_api import *


def _qualifying_individuals(tax_unit, period, parameters):
    entered = tax_unit("nj_cdcc_qualifying_individuals", period)
    count = tax_unit("count_cdcc_eligible", period)
    # Care before a birthday can be on Form 2441. Infer it only when
    # the federal award exceeds the most one person could generate.
    p = parameters(period).gov.irs.credits.cdcc
    federal = tax_unit("cdcc", period).astype(np.float64)
    exceeds_one = np.round(federal, 2) > p.max * p.phase_out.max
    person = tax_unit.members
    birthday = (
        person("is_tax_unit_dependent", period)
        & (person("age", period) == p.eligibility.child_age)
        & ~person("is_cdcc_eligible", period)
    )
    return where(entered > 0, entered, count + exceeds_one * tax_unit.sum(birthday))


def _residency_months(tax_unit, period):
    return np.clip(tax_unit("nj_cdcc_residency_months", period), 0, MONTHS_IN_YEAR)


def _full_year_eligible(tax_unit, period, rates):
    # Even twelve counted months can represent part-year residence.
    annual_income = tax_unit("nj_cdcc_full_year_taxable_income", period)
    return rates.calc(annual_income, right=True) > 0


def _matched_credit(tax_unit, period, rates, taxable_income, maximum=None):
    # The resident return sets the rate on each property tax option.
    federal = max_(tax_unit("cdcc", period).astype(np.float64), 0)
    credit = federal * rates.calc(taxable_income, right=True)
    if maximum is not None:
        credit = min_(credit, maximum)
    return credit * (_residency_months(tax_unit, period) / MONTHS_IN_YEAR)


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
        # A federal credit implies at least one qualifying individual.
        qualifying_individuals = max_(
            _qualifying_individuals(tax_unit, period, parameters), 1
        )
        maximum = p.max_amount.calc(qualifying_individuals)
        # Worksheet J caps the full-year credit before proration.
        return _matched_credit(
            tax_unit, period, p.rate, tax_unit("nj_taxable_income", period), maximum
        )

    def formula_2021(tax_unit, period, parameters):
        rates = parameters(period).gov.states.nj.tax.income.credits.cdcc.rate
        return _matched_credit(
            tax_unit, period, rates, tax_unit("nj_taxable_income", period)
        )

    def formula_2022(tax_unit, period, parameters):
        rates = parameters(period).gov.states.nj.tax.income.credits.cdcc.rate
        eligible = _full_year_eligible(tax_unit, period, rates)
        return eligible * _matched_credit(
            tax_unit, period, rates, tax_unit("nj_taxable_income", period)
        )
