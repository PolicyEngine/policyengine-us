from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.tax.income._filers import (
    minor_spouses_with_joint_amounts,
)
from policyengine_us.variables.gov.states.nm.tax.income.credits.nm_ctc_qualifying_children import (
    qualifying_children_for_age,
)


def _cents(amount):
    return np.rint(amount.astype(np.float64) * 100)


def _additional_joint_capital_deduction(tax_unit, period, irs, pool):
    # IRC 1211(b), Schedule D lines 16 and 21. Undo both separate
    # deductions, then net the spouses' gains and losses before the joint cap.
    sources = irs.gross_income.sources
    if "capital_gains" not in sources:
        return 0
    person = tax_unit.members
    gains = max_(0, _cents(person("capital_gains", period)))
    if "non_sch_d_capital_gains" in sources:
        gains += max_(0, _cents(person("non_sch_d_capital_gains", period)))
    filer_gains = tax_unit.sum(~person("is_tax_unit_dependent", period) * gains)
    losses = _cents(tax_unit_non_dep_sum("capital_losses", tax_unit, period))
    joint = min_(pool(losses), pool(filer_gains) + 100 * irs.ald.loss.capital.max.JOINT)
    separate = _cents(
        tax_unit("capital_losses_allowed_against_gains", period)
    ) + _cents(tax_unit("limited_capital_loss", period))
    return joint - pool(separate)


def _joint_interest(tax_unit, period, parameters, paired_head, pool, joint_agi):
    # IRC 221(e)(2) bars the deduction on both separate returns. Under
    # 221(c), a claim elsewhere disqualifies only that spouse's payment.
    if not above_the_line(parameters, period, ["student_loan_interest_ald"]):
        return 0
    person = tax_unit.members
    eligible = paired_head & ~person("claimed_as_dependent_on_another_return", period)
    paid = tax_unit.sum(eligible * _cents(person("student_loan_interest", period)))
    p = parameters(period).gov.irs.ald.student_loan_interest
    capped = clip(pool(paid), 0, 100 * p.cap.JOINT)
    # Publication 970 Worksheet 4-1 adds back foreign exclusions to AGI
    # before interest, after applying the joint capital loss limit.
    separate = pool(
        tax_unit.sum(paired_head * _cents(person("student_loan_interest_ald", period)))
    )
    magi = (
        joint_agi
        + separate
        + pool(_cents(tax_unit("section_911_excluded_income", period)))
    )
    for name in above_the_line(
        parameters, period, ["specified_possession_income", "puerto_rico_income"]
    ):
        magi += pool(_cents(tax_unit(name, period)))
    excess = magi - 100 * p.reduction.start.JOINT
    reduction = clip(excess / (100 * p.reduction.divisor.JOINT), 0, 1)
    return np.rint(capped * (1 - reduction)) - separate


def _separate_filer_basis(tax_unit, period, parameters, separate, agi, children):
    if not separate.any():
        return agi, children

    # With both separate returns in the model, use the marital unit to
    # pool the spouses' AGIs and qualifying children once per return.
    person = tax_unit.members
    marital_unit = person.marital_unit
    # The model marks a spouse under 18 as a dependent.
    separate_head = (
        person("is_tax_unit_head", period) & tax_unit.project(separate)
    ) | minor_spouses_with_joint_amounts(tax_unit, period, parameters)
    paired_head = (
        separate_head
        & (marital_unit.nb_persons() == 2)
        & (marital_unit.sum(separate_head) == 2)
    )
    paired = tax_unit.any(paired_head)

    def pool(values):
        total = marital_unit.sum(tax_unit.project(values))
        return tax_unit.sum(where(paired_head, total, 0))

    joint_agi = pool(_cents(agi))
    if paired.any():
        joint_agi -= _additional_joint_capital_deduction(
            tax_unit, period, parameters(period).gov.irs, pool
        )
        joint_agi -= _joint_interest(
            tax_unit, period, parameters, paired_head, pool, joint_agi
        )
        if not has_input_for_period(
            tax_unit.simulation, "nm_ctc_qualifying_children", period
        ):
            # IRC 152(c)(3)(A): the child can be younger than either spouse.
            older = marital_unit.max(person("age", period))
            oldest = tax_unit.max(where(paired_head, older, 0))
            joint_counts = qualifying_children_for_age(
                tax_unit, period, parameters, oldest
            )
            children = where(paired, joint_counts, children)
    joint_children = pool(children)
    # A household with just one separate return can supply the spouse's AGI.
    if has_input_for_period(
        tax_unit.simulation, "spouse_separate_adjusted_gross_income", period
    ):
        spouse_agi = tax_unit("spouse_separate_adjusted_gross_income", period)
        agi = agi.astype(np.float64) + where(separate, spouse_agi, 0)

    return (
        where(paired, joint_agi / 100, agi),
        where(paired, joint_children, children),
    )


class nm_ctc(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico child income tax credit"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://www.nmlegis.gov/Sessions/23%20Regular/final/HB0547.pdf#page=29",
        "https://www.irs.gov/pub/irs-prior/f1040sd--2025.pdf#page=2",
        "https://nmonesource.com/nmos/nmsa/en/item/4340/index.do#!fragment/zoupio-_Toc140503818/BQCwhgziBcwMYgK4DsDWszIQewE4BUBTADwBdoAvbRABwEtsBaAfX2zgEYAWABgFYeAZgAcHYQEoANMmylCEAIqJCuAJ7QA5BskRCYXAiUr1WnXoMgAynlIAhdQCUAogBknANQCCAOQDCTyVIwACNoUnZxcSA",
        "https://realfile.tax.newmexico.gov/2025pit-rc-ins.pdf#page=10",
    )
    defined_for = StateCode.NM
    end = "2031-12-31"  # NMSA 7-2-18.34(A)

    # Laws 2022, Chapter 47, Section 5(A): tax years beginning January 1, 2023.
    # https://www.nmlegis.gov/Sessions/22%20Regular/final/HB0163.pdf#page=14
    # Laws 2023, Chapter 211, Section 43(A) retains Section 9's 2023 onset.
    # https://www.nmlegis.gov/Sessions/23%20Regular/final/HB0547.pdf#page=118
    def formula_2023_01_01(tax_unit, period, parameters):
        # NMSA 7-2-2(A) uses federal AGI. PIT-RC points to PIT-1, line 9.
        agi = tax_unit("adjusted_gross_income", period)
        # NMSA 7-2-18.34(J)(2) defines qualifying children by IRC 152(c),
        # without the Social Security number requirement of the federal EITC.
        children = tax_unit("nm_ctc_qualifying_children", period)
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        # NMSA 7-2-18.34(A) allows the credit to "a taxpayer who is a resident
        # and is not a dependent of another individual". On a joint return a
        # spouse who is not a dependent may still claim it (PIT-RC: "your
        # spouse may still qualify to claim rebates or credits").
        every_filer_dependent = tax_unit("every_filer_is_dependent_elsewhere", period)
        # The model marks a spouse under 18 as a dependent, so the line above
        # misses one who files separately and can be claimed on another return.
        claimed_spouse = tax_unit.any(
            minor_spouses_with_joint_amounts(tax_unit, period, parameters)
            & tax_unit.members("claimable_as_dependent_on_another_return", period)
        )
        # NMSA 7-2-18.34(G) awards half of the hypothetical joint credit.
        agi, children = _separate_filer_basis(
            tax_unit, period, parameters, separate, agi, children
        )
        p = parameters(period).gov.states.nm.tax.income.credits.ctc
        amount = p.amount.calc(agi, right=True) * children
        denominator = where(separate, 2, 1)
        no_credit = every_filer_dependent | claimed_spouse
        return where(no_credit, 0, amount / denominator)
