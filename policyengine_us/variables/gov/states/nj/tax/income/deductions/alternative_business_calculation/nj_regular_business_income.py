from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.tax.income.adjusted_gross_income._nj_category_loss_offset import (
    nj_category_line_share,
)


class nj_regular_business_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey regular business income"
    unit = USD
    documentation = (
        "Regular business income for the New Jersey alternative business "
        "calculation (Schedule NJ-BUS-2, column A, lines 6a and 7): the "
        "filers' net profits from business, partnership income, S "
        "corporation income and net rents and royalties as reported on "
        "NJ-1040 lines 18, 21, 22 and 23, each category netted on its own "
        "over the whole return (both spouses on a joint return) and a net "
        "loss reported as zero. A dependent's income goes on the dependent's "
        "own return."
    )
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:3-9(c)(1)
        "https://pub.njleg.state.nj.us/Bills/2010/PL11/60_.HTM",
        "https://pub.njleg.state.nj.us/Bills/2026/PL26/22_.HTM",
        # 2026 Schedule NJ-BUS-2, lines 1a-4a, 6a and 7
        "https://www.nj.gov/treasury/taxation/pdf/current/resbus2.pdf#page=1",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        # N.J.S.A. 54A:3-9(c)(1): "the total of the subsection b., d., k.,
        # and p. categories of gross income determined pursuant to
        # N.J.S.54A:5-1 in accordance with N.J.S.54A:5-2", the amounts on
        # NJ-1040 lines 18, 23, 21 and 22, each netted over the return (both
        # spouses on a joint return) and floored once, as nj_gross_income
        # floors them.
        p = parameters(period).gov.states.nj.tax.income.gross_income
        cats = p.loss_eligible_categories
        person = tax_unit.members
        business_profits = nj_category_line_share(
            person, period, add(person, period, cats.category_b)
        )
        rents_and_royalties = nj_category_line_share(
            person, period, add(person, period, cats.category_d)
        )
        partnership_s_corp = person("nj_partnership_s_corp_income", period)
        filer = ~person("is_tax_unit_dependent", period)
        return tax_unit.sum(
            filer * (business_profits + rents_and_royalties + partnership_s_corp)
        )
