"""Shared helpers for state EITC formulas that partially track federal rules."""

from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import (
    _input_keys,
    get_branch_for_period,
    has_input,
)
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    NEUTRALIZED_BEHAVIORAL_RESPONSE_VARIABLES,
)
from policyengine_us.tools.section_911 import elects_section_911_exclusion


def eitc_filing_requirement_met(tax_unit, period, *, use_filing_input=False):
    """Infer federal filing or use a supplied filing fact for a state credit."""
    if use_filing_input and has_input(tax_unit.simulation, "tax_unit_is_filer", period):
        return tax_unit("tax_unit_is_filer", period)

    is_required = tax_unit("tax_unit_is_required_to_file", period)
    files_voluntarily = tax_unit("would_file_taxes_voluntarily", period)
    would_file_for_credits = tax_unit(
        "would_file_if_eligible_for_refundable_credit", period
    )
    return is_required | files_voluntarily | would_file_for_credits


def has_eitc_qualifying_child(tax_unit, period):
    """Check IRC 32(c)(3)(A) before the identification test in 32(c)(3)(D).

    A positive count supplied directly also establishes a qualifying child.
    A zero count can mean that every qualifying child lacks identification.
    """
    return (tax_unit("eitc_child_count", period) > 0) | tax_unit.any(
        tax_unit.members("is_eitc_qualifying_child", period)
    )


def meets_eitc_maximum_age(tax_unit, period, parameters):
    """Maryland waives only the minimum in IRC 32(c)(1)(A)(ii)(II)."""
    person = tax_unit.members
    maximum = parameters.gov.irs.credits.eitc.eligibility.age.max(period)
    # The maximum is in completed years. Either spouse can qualify.
    return tax_unit.any(
        ~person("is_tax_unit_dependent", period)
        & (np.floor(person("age", period)) <= maximum)
    )


def eitc_section_911_eligible(tax_unit, period):
    """26 U.S.C. 32(c)(1)(C): no EITC for anyone claiming section 911 benefits.

    State credits that recompute a federal-style EITC waive only the federal
    rules they name (age, SSN, separate filing), so this one still applies.
    """

    return ~elects_section_911_exclusion(tax_unit, period)


SSN_LIMITATION_WAIVED_BRANCH = "eitc_without_ssn_limitation"


def keep_return_as_filed(branch, tax_unit, period):
    """Give `branch` the AGI and behavioral responses of `tax_unit`'s simulation.

    A state credit that recomputes the federal EITC takes the amounts on the
    federal return as filed. The Maryland booklet (Instruction 18) has an ITIN
    filer calculate "the federal earned income credit disregarding the SSN
    requirement", and the Maine worksheet has the filer complete a "pro forma"
    federal EIC worksheet; the federal worksheet takes AGI from the return
    (2024 Form 1040 instructions, Worksheet A, line 3: "Enter the amount from
    Form 1040 or 1040-SR, line 11"). As inputs, the branch's AGI and
    responses cannot move with the changed credit, through the itemization
    election (whose 2020-2021 charitable deduction is above the line) or a
    response measured on the branch's own marginal rates. The credit is then
    computed on actual earnings, capital gains and AGI.
    """

    person = tax_unit.members
    variables = branch.tax_benefit_system.variables
    for variable in NEUTRALIZED_BEHAVIORAL_RESPONSE_VARIABLES:
        if not variables[variable].is_neutralized:
            branch.set_input(variable, period, person(variable, period))
    branch.set_input(
        "adjusted_gross_income", period, tax_unit("adjusted_gross_income", period)
    )


def identification_with_state_eitc_waiver(person, period, valid_ssn):
    """Apply the state's identification rule to a person covered by the waiver.

    36 M.R.S. 5219-S(7) accepts an ITIN "or a social security number ... on or
    before the due date for filing the return for the taxable year". The text
    leaves open whether the date limits the ITIN too. Maine Revenue Services
    applies it to both numbers, so this does as well.
    """
    has_tin = valid_ssn | person("has_tin", period)
    in_maine = person.household("state_code", period) == StateCode.ME
    if not in_maine.any():
        return has_tin
    issued_late = in_maine & ~person("me_eitc_tin_issued_by_due_date", period)
    return has_tin & ~issued_late


# Discard supplied results downstream of the state overrides.
EITC_IDENTIFICATION_OUTPUTS = (
    "filer_meets_eitc_identification_requirements",
    "eitc_demographic_eligible",
    "eitc_eligible",
    "eitc_young_child_count",  # Working Parents Tax Relief Act reform
    "eitc_maximum",
    "eitc_phase_in_rate",
    "eitc_phased_in",
    "eitc_phase_out_start",
    "eitc_phase_out_rate",
    "eitc_reduction",
)


def federal_eitc_tax_unit(tax_unit, period):
    """Return the calculation, units to recompute and filing condition.

    Maryland uses the allowable credit (10-704(c)-(d)) subject to the
    joint return requirement in IRC 32(d). Maine uses the federal filing
    fact for 5219-S(7) and the ordinary credit. The same inputs apply
    whichever state first creates the shared branch.
    """
    waived = tax_unit("state_eitc_ssn_limitation_waived", period)
    person = tax_unit.members
    valid_ssn = person("meets_eitc_identification_requirements", period)
    state = tax_unit.household("state_code", period)
    person_waived = tax_unit.project(waived)
    accepted = identification_with_state_eitc_waiver(person, period, valid_ssn)
    accepted = accepted & (valid_ssn | person_waived)
    # Without 5219-S(7), IRC 32(m) requires the work SSN itself to
    # have been issued in time, even if an ITIN met the deadline.
    late_work_ssn = tax_unit.project(state == StateCode.ME) & ~person(
        "me_eitc_ssn_issued_by_due_date", period
    )
    accepted = accepted & (person_waived | ~late_work_ssn)
    # The model's federal credit ignores issuance dates, but the return's own
    # figures reflect them. Recompute if the state differs from either.
    federal_ids = person("eitc_identification_accepted", period)
    timely_federal_ids = federal_ids & ~late_work_ssn
    child = person("is_eitc_qualifying_child", period)
    relevant = person("is_tax_unit_head_or_spouse", period) | child
    id_changed = tax_unit.any(
        relevant & ((accepted != federal_ids) | (accepted != timely_federal_ids))
    )

    inferred = eitc_filing_requirement_met(tax_unit, period)
    known = eitc_filing_requirement_met(tax_unit, period, use_filing_input=True)
    # IRC 32(d)(1) requires a joint federal return. Under 32(d)(2)(B), a
    # separated spouse who passes the marital test counts as unmarried.
    files = known | ((state == StateCode.MD) & ~tax_unit("tax_unit_is_joint", period))
    filing_changed = (files != inferred) | (files != known)
    # A known filer's positive federal credit already reflects the return, so
    # keep it. A zero may only mean the propensities predicted no return.
    refigure = (files != known) | (
        (files != inferred) & (tax_unit("eitc", period) == 0)
    )
    changed = id_changed | refigure
    if not changed.any():
        return tax_unit, changed, files

    branch = get_branch_for_period(
        tax_unit.simulation, SSN_LIMITATION_WAIVED_BRANCH, period
    )
    branch.delete_arrays("eitc")
    for name in EITC_IDENTIFICATION_OUTPUTS:
        if name in branch.tax_benefit_system.variables:
            branch.delete_arrays(name)
    keep_return_as_filed(branch, tax_unit, period)
    branch.set_input("eitc_ssn_limitation_waived", period, waived)
    # Set only the EITC identification test. Other credits retain their
    # federal SSN rules, including in itemization branches.
    branch.set_input("eitc_identification_accepted", period, accepted)
    # IRC 32(c)(3)(D) filters the count by identification. A supplied federal
    # count doesn't say which children it includes, so where the state treats
    # anyone's number differently, count the children themselves.
    branch.set_input(
        "eitc_child_count",
        period,
        where(
            id_changed,
            tax_unit.sum(child & accepted),
            tax_unit("eitc_child_count", period),
        ),
    )
    if filing_changed.any():
        # The federal formula ORs three inputs. A known nonfiler must
        # clear all three, even if a propensity or requirement is true.
        for name in (
            "tax_unit_is_required_to_file",
            "would_file_if_eligible_for_refundable_credit",
        ):
            branch.set_input(name, period, tax_unit(name, period) & files)
        voluntary = tax_unit("would_file_taxes_voluntarily", period)
        branch.set_input(
            "would_file_taxes_voluntarily",
            period,
            where(filing_changed, files, voluntary),
        )
    return branch.tax_unit, changed, files


def state_federal_eitc(tax_unit, period):
    """Keep the original credit for units unaffected by the state rules."""
    federal, changed, files = federal_eitc_tax_unit(tax_unit, period)
    credit = where(changed, federal("eitc", period), tax_unit("eitc", period))
    # A reform of the federal amount can omit the federal filing inputs.
    return where(files, credit, 0)


def pro_forma_federal_eitc(tax_unit, federal, period, branch_name, eligible, changed):
    """Evaluate the final federal formula under the state's age exception.

    Both calculations bypass filing and take-up inside the branch. Maryland
    applies IRC 32(d) to the result. Identification uses the original return.
    """
    recompute = (
        changed
        | (eligible != tax_unit("eitc_eligible", period))
        | ~tax_unit("takes_up_eitc", period)
        | ~eitc_filing_requirement_met(tax_unit, period)
    )
    if not recompute.any():
        return tax_unit("eitc", period)

    branch = get_branch_for_period(federal.simulation, branch_name, period)
    branch.delete_arrays("eitc")
    keep_return_as_filed(branch, federal, period)
    true = np.ones(federal.count, dtype=bool)
    branch.set_input("eitc_eligible", period, eligible)
    branch.set_input("takes_up_eitc", period, true)
    branch.set_input("would_file_taxes_voluntarily", period, true)
    return where(recompute, branch.tax_unit("eitc", period), tax_unit("eitc", period))


def leaves_living_apart_blank(tax_unit, period):
    """Whether each return has no entry for living apart in the last six months.

    If one return enters it, Core stores false for all the others. Only the
    situation shows whose entry it is. An array without one, as from a data
    file, answers for every return.
    """
    name = "eitc_spouses_lived_apart_last_six_months"
    simulation = tax_unit.simulation
    if not has_input_for_period(simulation, name, period):
        return np.ones(tax_unit.count, dtype=bool)
    # A later set_input supplies every row, even when the stored booleans
    # match Core's initial fill values. Descendants inherit that answer.
    replacements = getattr(simulation.get_holder(name), "_ltss_set_inputs", ())
    if replacements and any(
        variable == name and when == period and (branch, when) in replacements
        for variable, branch, when in _input_keys(simulation)
    ):
        return np.zeros(tax_unit.count, dtype=bool)
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )

    def is_blank(record):
        entries = (record or {}).get(name)
        if not isinstance(entries, dict):
            entries = {default: entries}
        return not any(
            value is not None and to_period(when).start.year == period.start.year
            for when, value in entries.items()
        )

    blank = [is_blank(record) for record in (situation.get("tax_units") or {}).values()]
    if all(blank) or tax_unit.count % len(blank):
        return np.zeros(tax_unit.count, dtype=bool)
    # A chart repeats the returns at each point.
    return np.tile(blank, tax_unit.count // len(blank))


def eitc_filing_status_eligible(
    tax_unit,
    period,
    parameters,
    separate_filer_eligible=None,
    *,
    filing_status=None,
    living_apart_blank=False,
    qualifying_child=None,
):
    """Apply IRC 32(d), optionally using a state's frozen exception switch.

    The switch enables the separated-spouse exception, rather than making
    every separate filer eligible. Once enabled, the exception also governs
    separated head-of-household filers, who are married under IRC 7703(a)
    unless separated under a decree (IRC 7703(a)(2)).
    Qualifying children are counted before identification requirements:
    IRC 32(c)(3)(D) limits the credit schedule, not the separated-spouse
    exception in IRC 32(d)(2)(B).
    A return marked in living_apart_blank counts as living apart.
    qualifying_child replaces is_eitc_qualifying_child.
    """

    if separate_filer_eligible is None:
        separate_filer_eligible = parameters(
            period
        ).gov.irs.credits.eitc.eligibility.separate_filer
    if filing_status is None:
        filing_status = tax_unit("filing_status", period)
    statuses = filing_status.possible_values
    separate = filing_status == statuses.SEPARATE
    if not separate_filer_eligible:
        return ~separate

    person = tax_unit.members
    # From 2021, IRC 32(d)(2)(A) determines marital status under IRC 7703(a)
    # only, so a separated filer whom IRC 7703(b) lets file as head of
    # household is still married for the EITC and needs the same exception.
    # is_separated on the head or spouse is the model's married-but-apart
    # indicator; head_of_household_eligible reads it for the 7703(b) route.
    separated = tax_unit.any(
        person("is_tax_unit_head_or_spouse", period) & person("is_separated", period)
    )
    separated_head_of_household = (
        filing_status == statuses.HEAD_OF_HOUSEHOLD
    ) & separated
    # IRC 7703(a)(2): "an individual legally separated from his spouse under
    # a decree of divorce or of separate maintenance shall not be considered
    # as married." Such a unit is unmarried for IRC 32(d)(2)(A), so neither
    # the separate-return nor the separated head-of-household branch needs
    # the exception.
    separated_under_decree = tax_unit.any(
        person("is_tax_unit_head_or_spouse", period)
        & person("is_separated_under_decree", period)
    )
    needs_exception = (separate | separated_head_of_household) & ~separated_under_decree
    if qualifying_child is None:
        qualifying_child = person("is_eitc_qualifying_child", period)
    has_resident_qualifying_child = tax_unit.any(
        qualifying_child
        & person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
    )
    # Another return's explicit answer masks the variable's is_separated
    # default on omitted rows. A blank alone grants no federal exception.
    name = "eitc_spouses_lived_apart_last_six_months"
    lived_apart = tax_unit(name, period)
    if has_input_for_period(tax_unit.simulation, name, period):
        lived_apart = where(
            leaves_living_apart_blank(tax_unit, period), separated, lived_apart
        )
    meets_separation_conditions = (
        lived_apart
        | tax_unit("eitc_legal_separation_and_apart_at_year_end", period)
        | living_apart_blank
    )
    return ~needs_exception | (
        has_resident_qualifying_child & meets_separation_conditions
    )


def calculate_eitc_demographic_eligibility(
    tax_unit, period, eitc_parameters, child_count=None
):
    """Apply the EITC child, age and dependency tests for a given law version."""

    if child_count is None:
        child_count = tax_unit("eitc_child_count", period)
    has_child = child_count > 0
    person = tax_unit.members
    age = person("age", period)
    student = person("is_full_time_student", period)
    min_age = where(
        student,
        eitc_parameters.eligibility.age.min_student,
        eitc_parameters.eligibility.age.min,
    )
    max_age = eitc_parameters.eligibility.age.max
    # Under IRC 32(c)(1)(A)(ii)(II), either spouse can meet the age test.
    # The maximum is the last eligible age in completed years.
    is_filer_or_spouse = ~person("is_tax_unit_dependent", period)
    meets_age_test = tax_unit.any(
        is_filer_or_spouse & (age >= min_age) & (np.floor(age) <= max_age)
    )
    # IRC 32(c)(1)(A)(ii)(III) and IRS Publication 596 require that, without
    # a qualifying child, neither filer can be another taxpayer's dependent.
    dependent_elsewhere = tax_unit(
        "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
    )
    return has_child | (meets_age_test & ~dependent_elsewhere)


def calculate_eitc_phase_out_start(
    tax_unit,
    period,
    eitc_parameters,
    child_count,
):
    """Return the EITC phase-out starting point for a chosen law version."""

    phase_out_start = eitc_parameters.phase_out.start.calc(child_count)
    phase_out_start += tax_unit(
        "tax_unit_is_joint", period
    ) * eitc_parameters.phase_out.joint_bonus.calc(child_count)
    return phase_out_start


def calculate_eitc_amount_from_parameters(
    tax_unit,
    period,
    eitc_parameters,
    child_count,
):
    """Calculate the uncapped EITC amount under a chosen parameter set."""

    earnings = tax_unit("eitc_earned_income", period)
    agi = tax_unit("adjusted_gross_income", period)
    maximum = eitc_parameters.max.calc(child_count)
    phase_in_rate = eitc_parameters.phase_in_rate.calc(child_count)
    phased_in = min_(maximum, earnings * phase_in_rate)
    phase_out_start = calculate_eitc_phase_out_start(
        tax_unit, period, eitc_parameters, child_count
    )
    phase_out_rate = eitc_parameters.phase_out.rate.calc(child_count)
    reduction = max_(0, max_(earnings, agi) - phase_out_start) * phase_out_rate
    limitation = max_(0, maximum - reduction)
    return min_(phased_in, limitation)


def calculate_eitc_max_agi_limit(
    tax_unit,
    period,
    eitc_parameters,
    child_count,
):
    """Return the maximum AGI at which a positive EITC remains available."""

    phase_out_start = calculate_eitc_phase_out_start(
        tax_unit, period, eitc_parameters, child_count
    )
    return phase_out_start + eitc_parameters.max.calc(
        child_count
    ) / eitc_parameters.phase_out.rate.calc(child_count)


def calculate_eitc_like_amount(
    tax_unit,
    period,
    parameters,
    child_count,
    demographic_eligible,
    filer_identification_eligible,
    separate_filer_eligible=None,
    eitc_parameters=None,
    investment_income_eligible=None,
):
    """Calculate a federal-style EITC amount using state-specific child/ID rules."""

    if eitc_parameters is None:
        eitc_parameters = parameters(period).gov.irs.credits.eitc
    if investment_income_eligible is None:
        investment_income_eligible = (
            tax_unit("eitc_relevant_investment_income", period)
            <= eitc_parameters.phase_out.max_investment_income
        )
    filing_status_eligible = eitc_filing_status_eligible(
        tax_unit, period, parameters, separate_filer_eligible
    )
    is_filer = eitc_filing_requirement_met(tax_unit, period)
    takes_up_eitc = tax_unit("takes_up_eitc", period)
    section_911_eligible = eitc_section_911_eligible(tax_unit, period)
    return (
        calculate_eitc_amount_from_parameters(
            tax_unit, period, eitc_parameters, child_count
        )
        * demographic_eligible
        * filer_identification_eligible
        * investment_income_eligible
        * filing_status_eligible
        * section_911_eligible
        * is_filer
        * takes_up_eitc
    )
