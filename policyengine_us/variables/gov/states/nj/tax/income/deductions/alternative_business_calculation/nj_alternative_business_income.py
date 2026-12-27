from policyengine_us.model_api import *


class nj_alternative_business_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey alternative business income or loss"
    unit = USD
    documentation = (
        "Alternative business income or loss for the New Jersey alternative "
        "business calculation (Schedule NJ-BUS-2, column B, line 6b): the "
        "filers' net profits from business, partnership income, S "
        "corporation income and net rents and royalties netted against one "
        "another, less any alternative business loss carried forward. A "
        "negative amount is a loss. When partnership_s_corp_income is "
        "entered as a combined amount without its parts, that combined "
        "amount is used as the partnership and S corporation share."
    )
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54A:3-9(a) and (b)
        "https://pub.njleg.state.nj.us/Bills/2010/PL11/60_.HTM",
        "https://pub.njleg.state.nj.us/Bills/2026/PL26/22_.HTM",
        # 2026 Schedule NJ-BUS-2, lines 1b-5b and 6b
        "https://www.nj.gov/treasury/taxation/pdf/current/resbus2.pdf#page=1",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        # N.J.S.A. 54A:3-9(a): a net loss in categories b., d., k. or p.
        # nets against the other gains and losses in those categories and
        # any loss carryforward. Schedule NJ-BUS-2 line 6b: "netting gains
        # with losses".
        p = parameters(period).gov.states.nj.tax.income.gross_income
        cats = p.loss_eligible_categories
        person = tax_unit.members
        business_profits = add(person, period, cats.category_b)
        rents_and_royalties = add(person, period, cats.category_d)
        # Use the parts when either is supplied, as
        # nj_partnership_s_corp_income does; otherwise the combined amount,
        # which may already net a partnership loss against S corporation
        # income.
        partnership_income = person("partnership_income", period)
        s_corp_income = person("s_corp_income", period)
        parts_supplied = (partnership_income != 0) | (s_corp_income != 0)
        partnership_s_corp = where(
            parts_supplied,
            partnership_income + s_corp_income,
            person("partnership_s_corp_income", period),
        )
        filer = ~person("is_tax_unit_dependent", period)
        netted = tax_unit.sum(
            filer * (business_profits + rents_and_royalties + partnership_s_corp)
        )
        carryforward = max_(
            tax_unit("nj_alternative_business_loss_carryforward", period), 0
        )
        return netted - carryforward
