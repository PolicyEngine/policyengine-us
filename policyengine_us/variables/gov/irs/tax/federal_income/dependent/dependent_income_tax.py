from numpy import clip
from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.before_credits.tax_at_main_rates import (
    amount_taxed_below_rate,
    tax_at_main_rates,
)
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)


def _regular_tax_with_preferential_gains(
    taxable_income,
    adjusted_net_cg,
    filing_status,
    bracket,
    cg,
    net_cg=None,
    rate_28_gain=0,
    unrecaptured_1250=0,
):
    """Regular federal income tax under IRC 1(a)-(d) and 1(h)(1)(A)-(F).

    Computes tax on regular-rate taxable income plus preferential tax on
    adjusted net capital gain (0%/15%/20%), unrecaptured section 1250 gain
    (25%), and 28-percent rate gain (collectibles and section 1202 gain),
    capped at the tax on total taxable income at main rates (IRC 1(h)(1)).
    """
    ti = max_(0, taxable_income)
    ancg = min_(max_(0, adjusted_net_cg), ti)
    net_cg_val = ancg if net_cg is None else max_(ancg, max_(0, net_cg))
    r28 = max_(0, rate_28_gain)
    u1250 = max_(0, unrecaptured_1250)

    below_25 = amount_taxed_below_rate(
        ti, filing_status, bracket, cg.regular_rate_limit
    )
    regular_base = max_(
        0,
        max_(ti - net_cg_val, min_(below_25, ti - ancg)),
    )
    ordinary_tax = tax_at_main_rates(regular_base, filing_status, bracket)

    t1 = cg.thresholds["1"][filing_status]
    t2 = cg.thresholds["2"][filing_status]

    income_less_ancg = max_(0, ti - ancg)
    cg_in_1 = max_(0, clip(ti, 0, t1) - income_less_ancg)
    cg_in_2 = min_(
        max_(0, ancg - cg_in_1),
        max_(0, clip(ti, 0, t2) - (regular_base + cg_in_1)),
    )
    cg_in_3 = max_(0, ancg - cg_in_1 - cg_in_2)

    main_cg_tax = (
        cg_in_1 * cg.rates["1"] + cg_in_2 * cg.rates["2"] + cg_in_3 * cg.rates["3"]
    )

    u1250_ded = max_(0, regular_base + net_cg_val - ti)
    taxed_u1250 = max_(0, min_(u1250, max_(0, net_cg_val - ancg)) - u1250_ded)
    u1250_tax = cg.unrecaptured_s_1250_rate * taxed_u1250

    taxed_28 = min_(
        r28,
        max_(0, ti - regular_base - ancg - taxed_u1250),
    )
    r28_tax = cg.other_cg_rate * taxed_28

    all_main_tax = tax_at_main_rates(ti, filing_status, bracket)
    return min_(all_main_tax, ordinary_tax + main_cg_tax + u1250_tax + r28_tax)


class dependent_income_tax_before_credits(Variable):
    value_type = float
    entity = Person
    label = "Dependent's own federal income tax before credits"
    unit = USD
    documentation = (
        "Federal individual income tax liability on a tax unit dependent's "
        "own return (Form 1040 and, where applicable, Form 8615 Kiddie Tax "
        "under IRC 1(g)). Applies the IRC 63(c)(5) dependent standard "
        "deduction, Single (or Married Filing Separately) regular and "
        "preferential capital gains brackets (including 28-percent rate gain; "
        "unrecaptured section 1250 gain is modeled at the TaxUnit level only), "
        "and stacks all Kiddie-Tax dependents' net unearned income onto the "
        "applicable parent's taxable income (higher-income spouse when married "
        "parents file separately under IRC 1(g)(5)(B), pooling siblings "
        "across both MFS parents' returns) with pro-rata "
        "allocation under IRC 1(g)(3) (for 2018-2019, applies the SECURE Act "
        "parent-rate election rather than former IRC 1(j)(4) estate/trust "
        "brackets)."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s1/#c",
        "https://uscode.house.gov/us/usc/t26/s1/#g",
        "https://uscode.house.gov/us/usc/t26/s1/#h",
        "https://uscode.house.gov/us/usc/t26/s63/#c-5",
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

        # Dependent's net capital gain, 28-percent rate gain (IRC 1(h)(4)),
        # and adjusted net capital gain (IRC 1(h)(3), 852(b)(3), 1222(11)).
        dep_ltcg = person("long_term_capital_gains", period) + max_(
            0, person("non_sch_d_capital_gains", period)
        )
        dep_stcg = person("short_term_capital_gains", period)
        dep_net_cg_no_div = max_(0, dep_ltcg + min_(0, dep_stcg))
        dep_28_reported = max_(
            0,
            person("long_term_capital_gains_on_collectibles", period)
            + person("long_term_capital_gains_on_small_business_stock", period),
        )
        dep_28_unnetted = max_(
            0,
            person("collectibles_gain_or_loss", period)
            + max_(0, person("section_1202_gain", period))
            - max_(0, -dep_stcg)
            - max_(0, person("total_long_term_capital_loss_carryover", period)),
        )
        dep_28_gain = min_(dep_net_cg_no_div, dep_28_reported + dep_28_unnetted)
        dep_qdiv = max_(0, person("qualified_dividend_income", period))
        dep_ancg_unearned = max_(0, dep_net_cg_no_div - dep_28_gain) + dep_qdiv
        dep_net_cg_unearned = dep_net_cg_no_div + dep_qdiv
        dep_ancg = min_(dep_ti, dep_ancg_unearned)
        dep_net_cg = min_(dep_ti, dep_net_cg_unearned)
        dep_28 = min_(dep_net_cg, dep_28_gain)

        married = person.marital_unit.nb_persons() == 2
        dep_fs = where(married, FilingStatus.SEPARATE, FilingStatus.SINGLE)

        # Form 8615 line 17: tax on child's taxable income at child's own rates.
        child_own_tax = _regular_tax_with_preferential_gains(
            dep_ti,
            dep_ancg,
            dep_fs,
            bracket,
            cg,
            net_cg=dep_net_cg,
            rate_28_gain=dep_28,
        )

        # Form 8615 lines 6-16 (IRC 1(g)(1)(B), (g)(3), (g)(5)): stack all
        # Kiddie-Tax dependents' net unearned income onto the parent's
        # taxable income and allocate the incremental tax pro rata.
        cg_denom = where(
            max_(dep_unearned, dep_net_cg_unearned) > 0,
            max_(dep_unearned, dep_net_cg_unearned),
            1,
        )
        dep_nui_qdiv = where(
            dep_unearned > 0, min_(dep_nui, dep_nui * dep_qdiv / cg_denom), 0
        )
        dep_nui_28 = where(
            dep_unearned > 0, min_(dep_28, dep_nui * dep_28_gain / cg_denom), 0
        )
        dep_nui_net_cg_no_div = where(
            dep_unearned > 0,
            min_(dep_nui - dep_nui_qdiv, dep_nui * dep_net_cg_no_div / cg_denom),
            0,
        )
        dep_nui_ancg = max_(0, dep_nui_net_cg_no_div - dep_nui_28) + dep_nui_qdiv

        unit_nui = person.tax_unit.sum(dep_nui)
        unit_nui_qdiv = person.tax_unit.sum(dep_nui_qdiv)
        unit_nui_28 = person.tax_unit.sum(dep_nui_28)
        unit_nui_net_cg_no_div = person.tax_unit.sum(dep_nui_net_cg_no_div)

        # IRC 1(g)(5)(B): when married parents file separately, use the return
        # of the parent with the greater taxable income (carrying the parent's
        # uncapped capital gain components into Form 8615) and pool siblings
        # across both MFS parents' tax units under IRC 1(g)(3).
        is_head = person("is_tax_unit_head", period)
        unit_ti = max_(0, person.tax_unit("taxable_income", period))
        unit_ancg = max_(0, person.tax_unit("adjusted_net_capital_gain", period))
        unit_net_cg = max_(0, person.tax_unit("net_capital_gain", period))
        unit_qdiv = min_(
            max_(
                0,
                person.tax_unit.sum(
                    ~person("is_tax_unit_dependent", period)
                    * max_(0, person("qualified_dividend_income", period))
                ),
            ),
            unit_net_cg,
        )
        unit_net_cg_no_div = max_(0, unit_net_cg - unit_qdiv)
        unit_28 = max_(0, person.tax_unit("capital_gains_28_percent_rate_gain", period))
        unit_u1250 = max_(
            0, person.tax_unit("schedule_d_unrecaptured_section_1250_gain", period)
        )
        parent_fs = person.tax_unit("filing_status", period)
        is_mfs_head = is_head & (parent_fs == FilingStatus.SEPARATE)
        mfs_max_ti = person.marital_unit.max(where(is_mfs_head, unit_ti, -1))
        other_is_higher = is_mfs_head & (mfs_max_ti > unit_ti)
        is_top_mfs = is_mfs_head & (unit_ti == mfs_max_ti)
        head_parent_ti = where(other_is_higher, mfs_max_ti, unit_ti)
        head_parent_ancg = where(
            other_is_higher,
            person.marital_unit.max(where(is_top_mfs, unit_ancg, 0)),
            unit_ancg,
        )
        head_parent_net_cg = where(
            other_is_higher,
            person.marital_unit.max(where(is_top_mfs, unit_net_cg, 0)),
            unit_net_cg,
        )
        head_parent_net_cg_no_div = where(
            other_is_higher,
            person.marital_unit.max(where(is_top_mfs, unit_net_cg_no_div, 0)),
            unit_net_cg_no_div,
        )
        head_parent_qdiv = where(
            other_is_higher,
            person.marital_unit.max(where(is_top_mfs, unit_qdiv, 0)),
            unit_qdiv,
        )
        head_parent_28 = where(
            other_is_higher,
            person.marital_unit.max(where(is_top_mfs, unit_28, 0)),
            unit_28,
        )
        head_parent_u1250 = where(
            other_is_higher,
            person.marital_unit.max(where(is_top_mfs, unit_u1250, 0)),
            unit_u1250,
        )
        head_total_nui = where(
            is_mfs_head,
            person.marital_unit.sum(where(is_mfs_head, unit_nui, 0)),
            unit_nui,
        )
        head_total_nui_qdiv = where(
            is_mfs_head,
            person.marital_unit.sum(where(is_mfs_head, unit_nui_qdiv, 0)),
            unit_nui_qdiv,
        )
        head_total_nui_28 = where(
            is_mfs_head,
            person.marital_unit.sum(where(is_mfs_head, unit_nui_28, 0)),
            unit_nui_28,
        )
        head_total_nui_net_cg_no_div = where(
            is_mfs_head,
            person.marital_unit.sum(where(is_mfs_head, unit_nui_net_cg_no_div, 0)),
            unit_nui_net_cg_no_div,
        )
        parent_ti = person.tax_unit.sum(where(is_head, head_parent_ti, 0))
        parent_ancg = person.tax_unit.sum(where(is_head, head_parent_ancg, 0))
        parent_net_cg = person.tax_unit.sum(where(is_head, head_parent_net_cg, 0))
        parent_net_cg_no_div = person.tax_unit.sum(
            where(is_head, head_parent_net_cg_no_div, 0)
        )
        parent_qdiv = person.tax_unit.sum(where(is_head, head_parent_qdiv, 0))
        parent_28 = person.tax_unit.sum(where(is_head, head_parent_28, 0))
        parent_u1250 = person.tax_unit.sum(where(is_head, head_parent_u1250, 0))
        total_nui = person.tax_unit.sum(where(is_head, head_total_nui, 0))
        total_nui_qdiv = person.tax_unit.sum(where(is_head, head_total_nui_qdiv, 0))
        total_nui_28 = person.tax_unit.sum(where(is_head, head_total_nui_28, 0))
        total_nui_net_cg_no_div = person.tax_unit.sum(
            where(is_head, head_total_nui_net_cg_no_div, 0)
        )

        # Recompute combined ANCG after stacking so parent 28%-rate / §1250
        # buckets absorb stacked net capital gain before falling into 0/15/20%.
        stacked_net_cg_no_div = parent_net_cg_no_div + total_nui_net_cg_no_div
        stacked_qdiv = parent_qdiv + total_nui_qdiv
        stacked_28 = parent_28 + total_nui_28
        stacked_ancg = (
            max_(0, stacked_net_cg_no_div - stacked_28 - parent_u1250) + stacked_qdiv
        )
        stacked_net_cg = stacked_net_cg_no_div + stacked_qdiv

        parent_tax_with_children = _regular_tax_with_preferential_gains(
            parent_ti + total_nui,
            stacked_ancg,
            parent_fs,
            bracket,
            cg,
            net_cg=stacked_net_cg,
            rate_28_gain=stacked_28,
            unrecaptured_1250=parent_u1250,
        )
        parent_tax_without_children = _regular_tax_with_preferential_gains(
            parent_ti,
            parent_ancg,
            parent_fs,
            bracket,
            cg,
            net_cg=parent_net_cg,
            rate_28_gain=parent_28,
            unrecaptured_1250=parent_u1250,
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
        remaining_28 = min_(remaining_ti, max_(0, dep_28 - dep_nui_28))
        remaining_net_cg = min_(remaining_ti, remaining_ancg + remaining_28)
        tax_on_remaining = _regular_tax_with_preferential_gains(
            remaining_ti,
            remaining_ancg,
            dep_fs,
            bracket,
            cg,
            net_cg=remaining_net_cg,
            rate_28_gain=remaining_28,
        )
        kiddie_tax = tax_on_remaining + child_parental_tax

        # IRC 1(g)(1): greater of regular tax without 1(g) or Kiddie Tax.
        return where(dep_nui > 0, max_(child_own_tax, kiddie_tax), child_own_tax)


class dependent_income_tax(Variable):
    value_type = float
    entity = Person
    label = "Dependent's own federal income tax"
    unit = USD
    documentation = (
        "From 2027, a lone filer's Federal Scholarship Tax Credit reduces "
        "their own federal income tax to the extent it exceeds the tax "
        "that earlier credits leave on the tax unit's return."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        "https://uscode.house.gov/us/usc/t26/s1/#c",
        "https://uscode.house.gov/us/usc/t26/s1/#g",
        "https://uscode.house.gov/us/usc/t26/s1/#h",
        "https://uscode.house.gov/us/usc/t26/s63/#c-5",
        "https://www.irs.gov/pub/irs-prior/i8615--2025.pdf",
        "https://uscode.house.gov/us/usc/t26/s25F/",
    )

    def formula(person, period, parameters):
        return person("dependent_income_tax_before_credits", period)

    def formula_2027_01_01(person, period, parameters):
        before = person("dependent_income_tax_before_credits", period)
        sole_filer = person.tax_unit.nb_persons() == 1
        credit = person.tax_unit("federal_scholarship_tax_credit", period)
        return_tax = person.tax_unit("income_tax_before_credits", period)
        p = parameters(period).gov.irs.credits.federal_scholarship
        if p.preceding_credits:
            earlier_credits = add(person.tax_unit, period, p.preceding_credits)
            return_tax = max_(return_tax - earlier_credits, 0)
        remaining_credit = max_(credit - return_tax, 0)
        return where(sole_filer, max_(before - remaining_credit, 0), before)
