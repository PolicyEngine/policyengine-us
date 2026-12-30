from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import (
    drop_recomputed_values,
    temporary_override_branch,
)
from policyengine_us.tools.pinned_tbs import get_pre_arpa_eitc_tbs
from policyengine_us.variables.gov.irs.credits.earned_income.eitc import (
    election_earnings,
)
from policyengine_us.variables.gov.states.ny.tax.income.adjusted_gross_income.ny_recomputed_federal_agi import (
    get_ny_recomputed_branch,
    ny_earned_income_with_addition,
    own_earned_income,
)


def own_if_left_out(stored, own):
    """An entry in one family sets the others in the same run to zero, so
    zero counts as left out, as in ny_earned_income_with_addition."""
    return where(stored > 0, stored, max_(0, own).astype(stored.dtype))


def annual_cents(amount):
    return np.rint(amount.astype(np.float64) * 100).astype(np.int64)


def eic_row_midpoint(cents):
    # 2021 IRS Publication 596, EIC Table. The lower endpoint is inclusive.
    return cents // 5_000 * 5_000 + 2_500


def ny_pre_arpa_federal_eitc(tax_unit, period, parameters):
    """The federal credit under pre-ARPA (2020) rules, which New York and New
    York City use for tax year 2021 (IT-215 line 10)."""
    simulation = tax_unit.simulation
    # IT-215 Worksheet A line 3 adds A-022 to earnings. Line 19a
    # already includes the same addition in recomputed federal AGI.
    addback = tax_unit("ny_dependent_care_addback", period)
    overrides = {}
    if addback.any():
        overrides["adjusted_gross_income"] = tax_unit(
            "ny_recomputed_federal_agi", period
        )
        # IT-215-I, caution for lines 6 and 8: elected earnings bypass
        # Worksheet A. Compare federal credits before the branch changes
        # AGI, earnings and the applicable federal rules.
        eitc = parameters(period).gov.irs.credits.eitc
        election_year = eitc.election_year
        current = tax_unit("eitc_earned_income", period)
        prior = election_earnings(tax_unit, period, election_year, parameters)
        # An entry for this year decides here. The credit below still takes 2019
        # earnings that exceed this year's plus the addition.
        kept = np.zeros(tax_unit.count, dtype=bool)
        if has_input_for_period(simulation, "eitc_earned_income", period):
            kept = current > 0
            current = own_if_left_out(current, own_earned_income(tax_unit, period))
        if has_input_for_period(simulation, "eitc_earned_income", election_year):
            # This year's filers, as in election_earnings, which also looks at
            # parent IDs when the filers' roles aren't entered.
            dependent = tax_unit.members("is_tax_unit_dependent", period)
            with temporary_override_branch(
                simulation,
                "ny_eitc_election",
                election_year,
                {"is_tax_unit_dependent": dependent},
            ) as branch:
                prior = own_if_left_out(
                    prior, own_earned_income(branch.tax_unit, election_year)
                )
        # Read the schedule directly. An intermediate entered on another
        # return can leave this return's corresponding variable at zero.
        children = tax_unit("eitc_child_count", period)
        joint = tax_unit("tax_unit_is_joint", period)
        maximum = eitc.max.calc(children)
        start = eitc.phase_out.start.calc(
            children
        ) + joint * eitc.phase_out.joint_bonus.calc(children)
        # Cents times basis points give millionths of a dollar, keeping
        # exact half dollars intact until the table rounds them up.
        per_dollar = 1_000_000
        phase_in = np.rint(eitc.phase_in_rate.calc(children) * 10_000).astype(np.int64)
        phase_out = np.rint(eitc.phase_out.rate.calc(children) * 10_000).astype(
            np.int64
        )
        agi = annual_cents(tax_unit("adjusted_gross_income", period))

        def federal_credit(earnings, income):
            # The worksheet takes the smaller credit when AGI limits it.
            # Only the reduction can increase when AGI exceeds earnings.
            excess = max_(0, max_(earnings, income) - start * 100)
            limit = maximum * per_dollar - phase_out * excess
            return min_(phase_in * earnings, max_(0, limit))

        current_cents = annual_cents(current)
        prior_cents = annual_cents(prior)
        credit = federal_credit(current_cents, agi)
        alternative = federal_credit(prior_cents, agi)
        if has_input_for_period(simulation, "eitc", period):
            entered = annual_cents(tax_unit("eitc", period)) * 10_000
            agi_row = eic_row_midpoint(agi)

            def matches(earnings, formula):
                table = federal_credit(eic_row_midpoint(earnings), agi_row)
                printed = (table + per_dollar // 2) // per_dollar * per_dollar
                return (entered == printed) | (entered == formula)

            current_match = matches(current_cents, credit)
            prior_match = matches(prior_cents, alternative)
            nearer = np.abs(entered - credit) <= np.abs(entered - alternative)
            use_current = where(current_match != prior_match, current_match, nearer)
            kept = kept | ((entered > 0) & use_current)
        gain = (prior > current) & (alternative >= credit + per_dollar // 100)
        elected = (addback > 0) & gain & ~kept
        overrides["eitc_earned_income"] = where(
            elected, prior, ny_earned_income_with_addition(tax_unit, period)
        )
    branch = get_override_branch(simulation, "ny_pre_arpa_eitc", period, overrides)
    branch.tax_benefit_system = get_pre_arpa_eitc_tbs(simulation.tax_benefit_system)
    # ARPA sections 9622 and 9624 changed eligibility, leaving the child
    # count, identification tests and investment income definition intact.
    # IT-215-I lines 6-8 also retain elected earnings and waiver exclusions.
    # Keep supplied facts, then retest eligibility (including the $3,650
    # investment limit on line 2) and calculate the pre-ARPA credit.
    drop_recomputed_values(
        branch,
        ["eitc"],
        preserve_inputs=(
            "is_eitc_qualifying_child",
            "meets_eitc_identification_requirements",
            "eitc_child_count",
            "filer_meets_eitc_identification_requirements",
            "eitc_relevant_investment_income",
            "eitc_earned_income",
            "eitc_excluded_medicaid_waiver_payments",
        ),
    )
    return branch.tax_unit("eitc", period)


class ny_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York EITC"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/606",  # (d)
        "https://www.tax.ny.gov/pdf/2021/inc/it215i_2021.pdf",
        # 2020 IT-215 instructions: recompute the federal credit with line
        # 19a when lines 19 and 19a differ.
        "https://www.tax.ny.gov/pdf/2020/inc/it215i_2020.pdf#page=2",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ny.tax.income.credits
        if p.eitc.decoupled:
            # NY decoupled from post-March 2020 IRC amendments for
            # TY 2021 (Tax Law 607(a), Part WWW Ch.58 Laws of 2020).
            # ARPA (March 11, 2021) expanded the federal EITC but NY
            # does not conform. Recompute the federal EITC with
            # pre-ARPA (2020) parameter values.
            federal_eitc = ny_pre_arpa_federal_eitc(tax_unit, period, parameters)
        else:
            # IT-215: the federal credit recomputed with recomputed federal
            # AGI (IT-201 line 19a) when it differs from federal AGI.
            branch = get_ny_recomputed_branch(tax_unit, period)
            if branch is None:
                federal_eitc = tax_unit("eitc", period)
            else:
                federal_eitc = branch.calculate("eitc", period)
        tentative_nys_eitc = federal_eitc * p.eitc.match
        income_tax_before_credits = tax_unit("ny_income_tax_before_credits", period)
        household_credit = tax_unit("ny_household_credit", period)
        capped_household_credit = min_(income_tax_before_credits, household_credit)
        return max_(0, tentative_nys_eitc - capped_household_credit)
