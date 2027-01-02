"""Income remaining after child allocations and monthly spousal deeming."""

from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    supplied_budget_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_income_after_support import (
    _monthly_earned_income,
    _prior_wages,
    ineligible_spouse_income_after_support,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse.ssi_spousal_deeming_child_allocations import (
    ssi_spousal_child_allocation_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.ssi_ineligible_child_allocation_monthly import (
    ssi_child_allocation,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    _entered_status,
    ssi_age_reached,
    ssi_payment_deferred,
)
from policyengine_us.variables.gov.ssa.ssi._ssi_living_arrangement_amount import (
    ssi_living_arrangement_amount,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)


def ssi_spouse_deemed_earned_income(
    person,
    period,
    parameters,
    earned_income=None,
    allocations=None,
    *,
    unearned_income=None,
):
    """The spouse's earnings after support paid, the student exclusion and allocations.

    ``earned_income`` replaces each person's own monthly earnings for a state
    that measures them by its own rules.
    """
    if allocations is None:
        allocations = person("ssi_spousal_deeming_child_allocations", period)
    # First, (a) determine the ineligible spouse's income, less the support
    # the spouse pays (416.1161(a)(10)).
    unearned, earned = ineligible_spouse_income_after_support(
        person, period, earned=earned_income, unearned=unearned_income
    )
    if earned_income is None and has_input_for_period(
        person.simulation, "monthly_employment_income", period
    ):
        # Apply the fallback before both the deeming threshold and exclusions.
        fallback = missing_spouse_schedule(
            person, period, parameters, person("is_ssi_aged_blind_disabled", period)
        )
        if fallback.any():
            _, average = ineligible_spouse_income_after_support(
                person,
                period,
                earned=person("ssi_earned_income_after_spousal_loss", period),
            )
            earned = where(fallback, average, earned)
    # SI 00820.510 E.1 gives a student spouse a separate exclusion even if the
    # claimant is also a working student.
    student_exclusion = ssi_student_exclusion(
        person,
        period,
        parameters,
        lambda month: person("ssi_ineligible_spouse_student_earned_income", month),
        deemor=True,
    )
    earned = max_(0, earned - student_exclusion)
    # Next, (b) child allocations come off unearned income first, so only the
    # remaining allocations come off earned income.
    return max_(0, earned - max_(0, allocations - unearned))


def ssi_spouse_deemed_unearned_income(person, period, allocations=None):
    """The spouse's unearned income after support paid and child allocations."""
    if allocations is None:
        allocations = person("ssi_spousal_deeming_child_allocations", period)
    unearned, _ = ineligible_spouse_income_after_support(person, period)
    return max_(0, unearned - allocations)


def missing_spouse_schedule(person, period, parameters, candidates):
    """Keep annual deeming for a claim requiring an unrecorded state rate."""
    missing = np.zeros(person.count, dtype=bool)
    state = person.household("state_code", period)
    home = person.household("de_ssp_living_arrangement", period)
    de = (
        candidates
        & (state == StateCode.DE)
        & person("is_adult", period.this_year)
        & (home == home.possible_values.CERTIFIED_RESIDENTIAL_CARE_HOME)
    )
    dc = candidates & (state == StateCode.DC)
    if not (de | dc).any():
        return missing
    spouse = _ssi_spouse_index(person, period)
    safe = np.maximum(spouse, 0)
    relevant = (
        (de | dc) & (spouse >= 0) & person("is_ssi_ineligible_spouse", period)[safe]
    )
    if not relevant.any():
        return missing
    year = period.this_year.offset(-1)
    pay = _prior_wages(person, year)
    relevant &= (pay[-2:, safe] >= 0).any(axis=0)
    for month in period.this_year.get_subperiods(MONTH):
        if not relevant.any() or not has_input_for_period(
            person.simulation, "monthly_employment_income", month
        ):
            return missing
        relevant &= person("monthly_employment_income", month)[safe] >= 0
    for month in year.get_subperiods(MONTH)[-2:]:
        present = relevant & (pay[month.start.month - 1, safe] >= 0)
        if (present & de).any():
            rates = parameters(month).gov.states.de.dhss.ssp.amount
            if not hasattr(rates, "individual") or not hasattr(rates, "couple"):
                missing |= present & de
        if (present & dc).any():
            rates = parameters(month).gov.states.dc.dhcf.ossp.payment
            # All DC arrangements, including NONE, start together.
            if not hasattr(rates.individual, "NONE") or not hasattr(
                rates.couple, "NONE"
            ):
                missing |= present & dc
    return missing


def _within_income_limits(
    person, month, parameters, deemed, active, rate_month=None, *, state_rates=False
):
    """Test the federal limits, including supplements only for state payments."""
    p = parameters(rate_month or month).gov
    rates = p.ssa.ssi.amount
    individual = ssi_living_arrangement_amount(
        person, month, parameters, rates.individual
    )
    couple = ssi_living_arrangement_amount(person, month, parameters, rates.couple)
    # SI 02005.001 C.3 includes equality in the federal test.
    own = ssi_countable_income(person, month, parameters, spousal_deemed=0)
    individual_ok = own <= individual
    couple_ok = own + deemed <= couple
    if not state_rates:
        return individual_ok & couple_ok

    # The state eligibility flags depend on SSI resources, which in turn
    # read this income. Use only the arrangement here.
    state = person.household("state_code", month)
    home = person.household("de_ssp_living_arrangement", month)
    de = (
        (state == StateCode.DE)
        & person("is_adult", month.this_year)
        & (home == home.possible_values.CERTIFIED_RESIDENTIAL_CARE_HOME)
    )
    dc = state == StateCode.DC
    de &= active
    dc &= active
    # State-only eligibility requires a positive supplement.
    amount = p.states.de.dhss.ssp.amount
    if de.any() and hasattr(amount, "individual") and hasattr(amount, "couple"):
        individual += de * p.states.de.dhss.ssp.amount.individual
        couple += de * p.states.de.dhss.ssp.amount.couple
    payment = p.states.dc.dhcf.ossp.payment
    if (
        dc.any()
        and hasattr(payment.individual, "NONE")
        and hasattr(payment.couple, "NONE")
    ):
        arrangement = person("dc_ossp_living_arrangement", month)
        individual += dc * p.states.dc.dhcf.ossp.payment.individual[arrangement]
        couple += dc * p.states.dc.dhcf.ossp.payment.couple[arrangement]
    return (individual_ok | (own < individual)) & (couple_ok | (own + deemed < couple))


def payment_spouse_income(person, period, parameters, current, *, state_rates=False):
    """20 CFR 416.420(a)-(b). Keep current budgets for the eligibility tests."""
    name = "monthly_employment_income"
    if not has_input_for_period(person.simulation, name, period):
        return current
    if (
        supplied_budget_value(
            person,
            period,
            "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
            "ssi_earned_income_deemed_from_ineligible_spouse",
        )
        is not None
    ):
        return current
    spouse = _ssi_spouse_index(person, period)
    safe = np.maximum(spouse, 0)
    continuing = (spouse >= 0) & person("is_ssi_ineligible_spouse", period)[safe]
    arrangement = person("ssi_federal_living_arrangement", period)
    continuing &= arrangement != arrangement.possible_values.MEDICAL_TREATMENT_FACILITY
    for month in period.this_year.get_subperiods(MONTH):
        if not continuing.any() or not has_input_for_period(
            person.simulation, name, month
        ):
            return current
        continuing &= person(name, month)[safe] >= 0
    if not continuing.any():
        return current

    continuing &= ~missing_spouse_schedule(person, period, parameters, continuing)
    continuing &= _within_income_limits(
        person, period, parameters, current, continuing, state_rates=state_rates
    )
    budget = period.offset(-2)
    restart = np.zeros(person.count, dtype=bool)
    # POMS SI 02005.005 A.4 applies from the April 2005 payment.
    exclude_nonrecurring = period.start.date >= date(2005, 4, 1)
    previous = period.offset(-1)
    previous_zero = np.zeros(person.count, dtype=bool)
    disregard = np.zeros(person.count, dtype=bool)
    for month in (previous, budget, period.offset(-3)):
        if not continuing.any():
            return current
        if month < budget and not (previous_zero & continuing & ~restart).any():
            break
        eligible = np.ones(person.count, dtype=bool)
        if has_input_for_period(person.simulation, "is_ssi_eligible", month):
            eligible &= where(
                _entered_status(person, month, "is_ssi_eligible"),
                person("is_ssi_eligible", month),
                True,
            )
        if month.this_year == period.this_year:
            eligible &= ssi_age_reached(person, month, parameters) & np.logical_not(
                ssi_payment_deferred(person, month, parameters)
            )
            eligible &= where(
                _entered_status(person, month, "meets_ssi_resource_test"),
                person("meets_ssi_resource_test", month),
                True,
            )
            deemed = ssi_spouse_deemed_income(person, month, parameters)
            if month == previous and exclude_nonrecurring:
                previous_zero = deemed == 0
            eligible &= _within_income_limits(
                person, month, parameters, deemed, continuing, state_rates=state_rates
            )
        else:
            # Prior-year wage entries need no prior-year demographic record.
            wages = _prior_wages(person, month.this_year)
            present = continuing & (wages[month.start.month - 1, safe] >= 0)
            if present.any():
                prior, _ = _wage_budget(person, period, parameters, spouse, month)
                if month == previous and exclude_nonrecurring:
                    previous_zero = present & (prior == 0)
                eligible &= ~present | _within_income_limits(
                    person,
                    period,
                    parameters,
                    prior,
                    present,
                    rate_month=month,
                    state_rates=state_rates,
                )
        if month < budget:
            # Third payment after a known gap, with no deeming in month two.
            disregard |= ~eligible & ~restart & previous_zero
        elif month == budget:
            # 416.420(b). The second payment uses the first eligible month.
            # For the third payment that month is already two months back.
            restart = continuing & ~eligible
            if exclude_nonrecurring:
                disregard = restart & (current == 0)
        else:
            continuing &= eligible

    payment, applies = _wage_budget(person, period, parameters, spouse, budget)
    if restart.any():
        first, first_applies = _wage_budget(
            person, period, parameters, spouse, period.offset(-1)
        )
        payment = where(restart, first, payment)
        applies = where(restart, first_applies, applies)
    payment = where(disregard, 0, payment)
    applies = applies & ~disregard
    # uncapped_ssi uses the current month's rate. Express the budget-month
    # reduction against that rate when the spouse crosses the deeming threshold.
    rates = parameters(period).gov.ssa.ssi.amount
    budget_rate = ssi_living_arrangement_amount(
        person, period, parameters, where(applies, rates.couple, rates.individual)
    )
    reduction = max_(
        0, payment + (person("ssi_amount_if_eligible", period) - budget_rate)
    )
    return where(continuing, reduction, current)


def _wage_budget(person, period, parameters, spouse, budget):
    wages = _monthly_earned_income(person, period, spouse, budget)
    year = budget.this_year
    unearned = spouse_unearned = None
    allocations = None
    if year != period.this_year:
        # 416.1163(b). Use the budget year's rate difference without
        # requiring a second set of household and parent records.
        rates = parameters(budget).gov.ssa.ssi.amount
        child = ssi_child_allocation(
            person, period, parameters, base_amount=rates.couple - rates.individual
        )
        allocations = ssi_spousal_child_allocation_total(person, period, child)
        # The annual sources include totals that can be supplied in parts.
        sources = parameters(year).gov.ssa.ssi.income.sources.unearned
        inputs = (
            "ssi_unearned_income",
            *sources,
            "taxable_pension_income",
            "tax_exempt_pension_income",
            "taxable_private_pension_income",
            "taxable_public_pension_income",
            "tax_exempt_private_pension_income",
            "tax_exempt_public_pension_income",
            "social_security_retirement",
            "social_security_disability",
            "social_security_dependents",
            "social_security_survivors",
            "taxable_retirement_distributions",
            "tax_exempt_retirement_distributions",
            "rental_income",
        )
        own = np.zeros(person.count, dtype=bool)
        for name in inputs:
            own |= _entered_status(person, year, name)
        if own.any():
            unearned = where(
                own,
                person("ssi_unearned_income", year).astype(np.float64) / MONTHS_IN_YEAR,
                person("ssi_unearned_income", period),
            )
        after_support, _ = ineligible_spouse_income_after_support(
            person, period, unearned=unearned, earned=wages
        )
        spouse_unearned = max_(0, after_support - allocations)
    earned = ssi_spouse_deemed_earned_income(
        person, period, parameters, wages, allocations, unearned_income=unearned
    )
    applies = ssi_spouse_deeming_applies(
        person,
        period,
        parameters,
        spouse_earned=earned,
        spouse_unearned=spouse_unearned,
    )
    payment = ssi_spouse_deemed_income(
        person,
        period,
        parameters,
        spouse_earned=earned,
        spouse_unearned=spouse_unearned,
        deeming_applies=applies,
    )
    return payment, applies


def ssi_spouse_deeming_applies(
    person, period, parameters, spouse_earned=None, spouse_unearned=None
):
    """Deem income when the spouse has more left than the difference in rates."""
    # is_ssi_spousal_deeming_applies_monthly adds the exception for the $30
    # facility rate in 20 CFR 416.1163(f)(5).
    if spouse_earned is None:
        spouse_earned = person(
            "ssi_earned_income_deemed_from_ineligible_spouse_monthly", period
        )
    if spouse_unearned is None:
        spouse_unearned = person(
            "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", period
        )
    p = parameters(period).gov.ssa.ssi.amount
    return person("is_ssi_aged_blind_disabled", period) & (
        spouse_earned + spouse_unearned > p.couple - p.individual
    )


def ssi_spouse_deemed_income(
    person,
    period,
    parameters,
    *,
    individual_earned=None,
    spouse_earned=None,
    spouse_unearned=None,
    deeming_applies=None,
    general_exclusion=None,
    in_kind_support=None,
):
    """Apply the same exclusions to the combined budget and claimant's own budget.

    ``in_kind_support`` replaces SSI's in-kind support and maintenance (ISM).
    """
    if deeming_applies is None:
        deeming_applies = person("is_ssi_spousal_deeming_applies_monthly", period)
    if spouse_earned is None:
        spouse_earned = person(
            "ssi_earned_income_deemed_from_ineligible_spouse_monthly", period
        )
    if spouse_unearned is None:
        spouse_unearned = person(
            "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", period
        )
    if individual_earned is None:
        # Both comparison budgets exclude the claimant's own student wages.
        individual_earned = max_(
            0,
            person("ssi_earned_income_after_spousal_loss", period)
            - person("ssi_blind_or_disabled_working_student_exclusion_monthly", period),
        )

    # SI 01320.150 B.1.a counts the claimant's ISM in both budgets, so their
    # difference applies the general exclusion once.
    if in_kind_support is None:
        in_kind_support = person("ssi_in_kind_support_and_maintenance_monthly", period)
    individual_unearned = person("ssi_unearned_income", period) + in_kind_support
    alone = _apply_ssi_exclusions_monthly(
        individual_earned, individual_unearned, parameters, period, general_exclusion
    )
    couple = _apply_ssi_exclusions_monthly(
        individual_earned + spouse_earned,
        individual_unearned + spouse_unearned,
        parameters,
        period,
        general_exclusion,
    )
    return where(
        person("is_ssi_aged_blind_disabled", period),
        deeming_applies * max_(0, couple - alone),
        0,
    )
