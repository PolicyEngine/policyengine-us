from numpy import clip
from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.before_credits.tax_at_main_rates import (
    tax_at_main_rates,
)
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)


def _regular_tax_with_preferential_gains(
    taxable_income, adjusted_net_cg, filing_status, bracket, cg
):
    """Regular federal income tax under IRC 1(a)-(d) and 1(h)(1)(A)-(D).

    Computes tax on ordinary taxable income at main rates plus preferential
    tax on adjusted net capital gain (qualified dividends and net long-term
    capital gain) using the 0%/15%/20% brackets, capped at the tax on total
    taxable income at main rates (IRC 1(h)(1)).
    """
    ti = max_(0, taxable_income)
    ancg = min_(max_(0, adjusted_net_cg), ti)
    ordinary = max_(0, ti - ancg)

    ordinary_tax = tax_at_main_rates(ordinary, filing_status, bracket)

    t1 = cg.thresholds["1"][filing_status]
    t2 = cg.thresholds["2"][filing_status]

    cg_in_1 = max_(0, clip(ti, 0, t1) - ordinary)
    cg_in_2 = min_(
        max_(0, ancg - cg_in_1),
        max_(0, clip(ti, 0, t2) - (ordinary + cg_in_1)),
    )
    cg_in_3 = max_(0, ancg - cg_in_1 - cg_in_2)

    cg_tax = cg_in_1 * cg.rates["1"] + cg_in_2 * cg.rates["2"] + cg_in_3 * cg.rates["3"]
    all_main_tax = tax_at_main_rates(ti, filing_status, bracket)
    return min_(all_main_tax, ordinary_tax + cg_tax)


class dependent_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Dependent's own federal income tax"
    unit = USD
    documentation = (
        "Federal individual income tax liability on a tax unit dependent's "
        "own return (Form 1040 and, where applicable, Form 8615 Kiddie Tax "
        "under IRC 1(g)). Applies the IRC 63(c)(5) dependent standard "
        "deduction, Single (or Married Filing Separately) regular and "
        "preferential capital gains brackets, and stacks all Kiddie-Tax "
        "dependents' net unearned income onto the claimant tax unit's taxable "
        "income with pro-rata allocation under IRC 1(g)(3) (for 2018-2019, "
        "applies the SECURE Act parent-rate election rather than former "
        "IRC 1(j)(4) estate/trust brackets)."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/1#c",
        "https://www.law.cornell.edu/uscode/text/26/1#g",
        "https://www.law.cornell.edu/uscode/text/26/1#h",
        "https://www.law.cornell.edu/uscode/text/26/63#c_5",
        "https://www.irs.gov/pub/irs-prior/i8615--2025.pdf",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov
        if p.contrib.ubi_center.flat_tax.abolish_federal_income_tax:
            return 0

        bracket = p.irs.income.bracket
        cg = p.irs.capital_gains

        dep_ti = person("dependent_taxable_income", period)
        dep_unearned = person("dependent_unearned_income", period)
        dep_nui = person("dependent_net_unearned_income", period)

        # Dependent's adjusted net capital gain (qualified dividends plus net
        # long-term capital gain including mutual-fund capital gain
        # distributions after short-term losses, IRC 1(h)(3), 852(b)(3), 1222(11)).
        dep_ltcg = person("long_term_capital_gains", period) + max_(
            0, person("non_sch_d_capital_gains", period)
        )
        dep_stcg = person("short_term_capital_gains", period)
        dep_net_cg = max_(0, dep_ltcg + min_(0, dep_stcg))
        dep_qdiv = max_(0, person("qualified_dividend_income", period))
        dep_pref_unearned = dep_net_cg + dep_qdiv
        dep_ancg = min_(dep_ti, dep_pref_unearned)

        married = person.marital_unit.nb_persons() == 2
        dep_fs = where(married, FilingStatus.SEPARATE, FilingStatus.SINGLE)

        # Form 8615 line 17: tax on child's taxable income at child's own rates.
        child_own_tax = _regular_tax_with_preferential_gains(
            dep_ti, dep_ancg, dep_fs, bracket, cg
        )

        # Form 8615 lines 6-16 (IRC 1(g)(1)(B) and (g)(3)): stack all
        # Kiddie-Tax dependents' net unearned income onto the parent's
        # taxable income and allocate the incremental tax pro rata.
        total_nui = person.tax_unit.sum(dep_nui)
        dep_nui_ancg = where(
            dep_unearned > 0,
            min_(
                dep_ancg,
                dep_nui
                * min_(
                    1,
                    dep_pref_unearned / where(dep_unearned > 0, dep_unearned, 1),
                ),
            ),
            0,
        )
        total_nui_ancg = person.tax_unit.sum(dep_nui_ancg)

        parent_ti = max_(0, person.tax_unit("taxable_income", period))
        parent_fs = person.tax_unit("filing_status", period)
        parent_ancg = min_(
            parent_ti,
            max_(0, person.tax_unit("adjusted_net_capital_gain", period)),
        )

        parent_tax_with_children = _regular_tax_with_preferential_gains(
            parent_ti + total_nui,
            parent_ancg + total_nui_ancg,
            parent_fs,
            bracket,
            cg,
        )
        parent_tax_without_children = _regular_tax_with_preferential_gains(
            parent_ti, parent_ancg, parent_fs, bracket, cg
        )
        allocable_parental_tax = max_(
            0, parent_tax_with_children - parent_tax_without_children
        )

        child_share = where(
            total_nui > 0, dep_nui / where(total_nui > 0, total_nui, 1), 0
        )
        child_parental_tax = child_share * allocable_parental_tax

        remaining_ti = max_(0, dep_ti - dep_nui)
        remaining_ancg = min_(remaining_ti, max_(0, dep_ancg - dep_nui_ancg))
        tax_on_remaining = _regular_tax_with_preferential_gains(
            remaining_ti, remaining_ancg, dep_fs, bracket, cg
        )
        kiddie_tax = tax_on_remaining + child_parental_tax

        # IRC 1(g)(1): greater of regular tax without 1(g) or Kiddie Tax.
        return where(dep_nui > 0, max_(child_own_tax, kiddie_tax), child_own_tax)
