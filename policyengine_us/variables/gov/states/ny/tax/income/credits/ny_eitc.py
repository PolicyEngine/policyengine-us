from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import (
    drop_recomputed_values,
    temporary_override_branch,
)
from policyengine_us.tools.pinned_tbs import get_pre_arpa_eitc_tbs
from policyengine_us.variables.gov.irs.credits.earned_income.eitc import (
    election_earnings,
)
from policyengine_us.variables.gov.irs.credits.earned_income.eitc_phased_in import (
    phase_in,
)
from policyengine_us.variables.gov.irs.credits.earned_income.eitc_reduction import (
    phase_out,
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
        election_year = parameters(period).gov.irs.credits.eitc.election_year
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
        maximum = tax_unit("eitc_maximum", period)
        credit = min_(
            phase_in(tax_unit, period, current),
            max_(0, maximum - phase_out(tax_unit, period, current)),
        )
        alternative = min_(
            phase_in(tax_unit, period, prior),
            max_(0, maximum - phase_out(tax_unit, period, prior)),
        )
        if has_input_for_period(simulation, "eitc", period):
            # An entered credit nearer to this year's shows this year's earnings.
            entered = tax_unit("eitc", period)
            nearer = np.abs(entered - credit) <= np.abs(entered - alternative)
            kept = kept | ((entered > 0) & nearer)
        gain = (prior > current) & (alternative >= credit + 0.01)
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
