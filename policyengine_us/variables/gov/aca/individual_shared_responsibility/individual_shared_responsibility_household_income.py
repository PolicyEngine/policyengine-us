from contextlib import contextmanager

from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import temporary_override_branch
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_magi import (
    magi_household_income,
)
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    gross_capital_gains,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    BUSINESS_LOSS_SOURCES,
)
from policyengine_us.variables.household.demographic.person.dependent_lives_with_spouse import (
    dependent_uses_separate_loss_limit,
)


def cents(value):
    return np.rint(value.astype(np.float64) * 100)


def input_rows(population):
    # SimulationBuilder retains the original entity entries separately.
    sim = population.simulation
    situation = sim.situation_input or getattr(sim, "_ltss_builder_input", None) or {}
    return situation.get(population.entity.plural, {})


def entered_2014(population, period, name, fallback):
    """Use supplied totals, including zero, only for the rows that supplied them."""
    sim = population.simulation
    if period not in population.get_holder(name).get_input_periods(sim.branch_name):
        return fallback
    values = population(name, period)
    rows = input_rows(population)
    if not rows:
        return values

    def supplied(row):
        value = row.get(name)
        if isinstance(value, dict):
            return any(
                str(key) == str(period) and v is not None for key, v in value.items()
            )
        return value is not None

    mask = np.array([supplied(rows.get(key, {})) for key in population.ids])
    return where(mask, values, fallback)


@contextmanager
def filing_unit_2014(tax_unit, period):
    # Filing status checks qualifying relatives' gross income, which reads the
    # dividend and the relative's taxable Social Security. Their amounts and
    # limits start after 2014, so both count only when entered.
    person = tax_unit.members
    inputs = {
        name: entered_2014(person, period, name, person.filled_array(0.0))
        for name in ("ak_permanent_fund_dividend", "dependent_taxable_social_security")
    }
    with temporary_override_branch(
        tax_unit.simulation, "aca_2014_filing", period, inputs
    ) as branch:
        yield branch.tax_unit


def gross_income_2014(person, period, parameters):
    # The general gross income calculation calls retirement limits not
    # available in 2014 through both unemployment and Social Security.
    gross = np.zeros(person.count, dtype=np.float64)
    for source in parameters(period).gov.irs.gross_income.sources:
        # Alaska's dividend and eligibility parameters start in 2015.
        if source in ("taxable_social_security", "ak_permanent_fund_dividend"):
            value = entered_2014(person, period, source, person.filled_array(0.0))
        elif source == "taxable_unemployment_compensation":
            value = entered_2014(
                person,
                period,
                source,
                person("total_unemployment_compensation", period),
            )
        elif source == "irs_employment_income":
            wages = cents(
                entered_2014(
                    person,
                    period,
                    "employment_income",
                    person("employment_income_before_lsr", period),
                )
            )
            name = "pre_tax_contributions"
            payroll = add(person, period, parameters(period).gov.irs.gross_income[name])
            wages -= cents(entered_2014(person, period, name, payroll))
            value = entered_2014(person, period, source, wages / 100)
        elif source == "taxable_dependent_care_benefits":
            # The exclusion depends on the filing status.
            with filing_unit_2014(person.simulation.tax_unit, period) as unit:
                value = unit.members(source, period)
        else:
            value = person(source, period)
        gross += max_(0, cents(value))
    gross -= cents(person("excluded_medicaid_waiver_payments", period))
    return cents(entered_2014(person, period, "irs_gross_income", gross / 100))


def claimed_dependent_elsewhere(person, period):
    return person("is_tax_unit_dependent", period) & person(
        "claimed_as_dependent_on_another_return", period
    )


class individual_shared_responsibility_household_income(Variable):
    value_type = float
    dtype = np.float64
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    label = "Individual shared responsibility household income"
    documentation = "Section 5000A(c)(4) counts modified AGI for filers and required dependents, excluding untaxed Social Security."
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2016-title26/html/USCODE-2016-title26-subtitleD-chap48-sec5000A.htm",
    )

    def formula_2014_01_01(tax_unit, period, parameters):
        person = tax_unit.members
        dependent = person("is_tax_unit_dependent", period)
        gross = gross_income_2014(person, period, parameters)
        penalty = cents(person("early_withdrawal_penalty", period))
        excluded = cents(tax_unit("section_911_excluded_income", period))
        # A reported total replaces the filers' losses, half of their
        # self-employment tax, savings penalties and student loan interest.
        # Dependents deduct their own amounts below.
        with filing_unit_2014(tax_unit, period) as unit:
            losses = cents(unit("loss_ald", period))
            status = unit("filing_status", period)
            borrower = unit.members("student_loan_interest_ald_eligible", period)
        half_se_tax = cents(tax_unit("self_employment_tax_ald", period))
        filer_gross = tax_unit.sum(~dependent * gross)
        deductions = losses + half_se_tax + tax_unit.sum(~dependent * penalty)
        # IRC 221 caps the interest on a return, then phases it out by income.
        # Separate filers aren't eligible and have a divisor of zero.
        p = parameters(period).gov.irs.ald.student_loan_interest
        paid = borrower * cents(person("student_loan_interest", period))
        unit_paid = tax_unit.sum(paid)
        excess = (filer_gross - deductions + excluded) / 100 - p.reduction.start[status]
        phase_out = max_(excess, 0) / max_(p.reduction.divisor[status], 1)
        allowed = min_(unit_paid, p.cap[status] * 100) * max_(1 - phase_out, 0)
        share = tax_unit.project(allowed / max_(unit_paid, 1))
        student_interest = entered_2014(
            person, period, "student_loan_interest_ald", paid * share / 100
        )
        deductions += tax_unit.sum(~dependent * cents(student_interest))
        deductions = entered_2014(
            tax_unit, period, "above_the_line_deductions", deductions / 100
        )
        net = filer_gross - cents(deductions)
        agi = entered_2014(tax_unit, period, "adjusted_gross_income", net / 100)
        interest = cents(person("tax_exempt_interest_income", period))
        total = cents(agi) + tax_unit.sum(~dependent * interest)
        total += excluded
        if dependent.any():
            # Test gross income before losses. Enter the filing requirement
            # directly when another rule requires the dependent to file.
            netted = max_(0, cents(person("capital_gains", period)))
            tested = gross + cents(gross_capital_gains(person, period)) - netted
            p = parameters(period).gov.aca.individual_shared_responsibility
            required = entered_2014(
                person,
                period,
                "medicaid_person_is_required_to_file",
                tested > p.basic_deduction.SINGLE * 100,
            )
            counted = (
                dependent & required & ~claimed_dependent_elsewhere(person, period)
            )
            untaxed = entered_2014(
                person,
                period,
                "dependent_tax_exempt_social_security",
                person.filled_array(0.0),
            )
            business_losses = np.zeros(person.count, dtype=np.float64)
            for source in BUSINESS_LOSS_SOURCES:
                loss = max_(0, -cents(person(source, period)))
                if source == "rental_income":
                    # IRC 469, as in dependent_income_and_deductions.
                    suspended = person("dependent_suspended_rental_loss", period)
                    loss = max_(0, loss - max_(0, cents(suspended)))
                business_losses += loss
            limits = parameters(period).gov.irs.ald.loss.capital.max
            limit = where(
                dependent_uses_separate_loss_limit(person, period),
                round(limits.SEPARATE * 100),
                round(limits.SINGLE * 100),
            )
            gains = max_(0, cents(person("non_sch_d_capital_gains", period)))
            capital_losses = min_(
                cents(person("capital_losses", period)), gains + limit
            )
            dependent_agi = (
                gross
                - business_losses
                - capital_losses
                - cents(person("self_employment_tax_ald_person", period))
                - penalty
            )
            magi = entered_2014(
                person,
                period,
                "medicaid_magi_person",
                (dependent_agi + interest + cents(untaxed)) / 100,
            )
            total += tax_unit.sum(counted * (cents(magi) - cents(untaxed)))
        return max_(0, total) / 100

    def formula_2015_01_01(tax_unit, period, parameters):
        additions = [
            name
            for name in parameters(period).gov.hhs.medicaid.income.modification
            if name != "tax_exempt_social_security"
        ]
        family = ~claimed_dependent_elsewhere(tax_unit.members, period)
        return magi_household_income(
            tax_unit, period, parameters, family=family, additions=additions
        )
