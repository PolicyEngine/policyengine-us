"""Payment-event algebra and the reported Social Security benefit route.

This module never derives COLAs from benefit-income uprating. Historical events
are statutory rates; projections use the system's January-keyed Q3 schedule.
"""

from decimal import Decimal, ROUND_HALF_UP

import numpy as np
from policyengine_core.commons.formulas import MONTHS_IN_YEAR
from policyengine_core.model_api import Enum

from policyengine_us.tools.ssa_cola_history import validate_cola_rounding_rule


class SocialSecurityBenefitSource(Enum):
    reported = "Reported benefits"
    supplied_aime = "Supplied eligibility-level AIME"
    supplied_pia = "Supplied unreformed eligibility-level PIA"
    supplied_ratio_survivor = "Supplied-ratio survivor calculation"
    history = "Annual earnings history"


class SocialSecurityFund(Enum):
    unspecified = "Underlying trust fund not supplied"
    oasi = "Old-Age and Survivors Insurance"
    di = "Disability Insurance"


def projected_cola_rates(indices):
    """Return statutory rates after the first (anchor) January index year.

    A zero rounded increase does not reset the last effective COLA's Q3 base.
    """
    years = sorted(indices)
    if not years:
        return {}
    high_water = Decimal(str(indices[years[0]]))
    if not high_water.is_finite() or high_water <= 0:
        raise ValueError("SSA Q3 index levels must be finite and positive")
    rates = {}
    for year in years[1:]:
        index = Decimal(str(indices[year]))
        if not index.is_finite() or index <= 0:
            raise ValueError("SSA Q3 index levels must be finite and positive")
        rate = max(Decimal(0), index / high_water - 1).quantize(
            Decimal("0.001"), rounding=ROUND_HALF_UP
        )
        rates[year] = float(rate)
        if rate > 0:
            high_water = index
    return rates


def joint_cola_factor(events, first_payment, through_year, pp_changes, withheld):
    """One numerator per exposed event, including the withholding decision.

    Annual reported amounts use the payment-calendar-year convention. First
    payment month distinguishes the historical July events from January checks.
    This ratio is a population approximation, not a reconstructed rounded PIA.
    """
    factor = 1.0
    for event in events:
        year, month = event["payment_year"], event["payment_month"]
        if (year, month) < first_payment or year > through_year:
            continue
        validate_cola_rounding_rule(event["rounding_rule"])
        rate = float(event["rate"])
        delta = float(pp_changes.get(year, 0))
        factor *= cola_event_multiplier(rate, delta, withheld.get(year, False))
    return float(factor)


def cola_event_multiplier(rate, delta, withheld):
    """Shared scalar/vector algebra for an exposed payment event."""
    if (
        not np.all(np.isfinite(rate))
        or np.any(np.asarray(rate) < 0)
        or not np.all(np.isfinite(delta))
    ):
        raise ValueError("COLA rates must be nonnegative and changes finite")
    numerator = np.where(withheld, 1, 1 + np.maximum(0, rate + delta))
    return numerator / (1 + rate)


def cola_events(parameters, through_year):
    """Export the exact historical and projected payment-event schedule used."""
    history = parameters.gov.ssa.cola_history
    events = []
    for entry in reversed(history.rate.values_list):
        instant = entry.instant_str
        p = history(instant)
        effective_year = int(instant[:4])
        payment_year = effective_year + (p.effective_month == 12)
        events.append(
            dict(
                effective_date=instant,
                payment_year=int(payment_year),
                payment_month=int(p.first_payment_month),
                rate=float(entry.value),
                rounding_rule=int(p.pia_rounding),
                source="historical",
            )
        )
    last_actual = max(e["payment_year"] for e in events)
    if through_year > last_actual:
        indices = {
            year: parameters.gov.ssa.uprating(f"{year}-01-01")
            for year in range(last_actual, through_year + 1)
        }
        for year, rate in projected_cola_rates(indices).items():
            events.append(
                dict(
                    effective_date=f"{year - 1}-12-01",
                    payment_year=year,
                    payment_month=1,
                    rate=rate,
                    rounding_rule=2,
                    source="gov.ssa.uprating",
                )
            )
    return sorted(
        (e for e in events if e["payment_year"] <= through_year),
        key=lambda e: (e["payment_year"], e["payment_month"]),
    )


def benefit_with_levers(person, period, component, adjust_pia_ratio=None):
    """Selected benefit source with applicable levers, before any pension offset.

    ``adjust_pia_ratio``, where given, maps the component's PIA-ratio factor
    to the one applied: the retirement formula's sets it to 1 for a base the
    data-year projection already moved along the PIA formula path. It is
    called where the factor is read, so the variables are read in the same
    order with or without it."""
    prefix = f"social_security_{component}"
    base = person(f"{prefix}_base", period)
    reported = (
        person(f"{prefix}_source", period) == SocialSecurityBenefitSource.reported
    )
    reported_benefit = (
        base
        * np.where(
            reported,
            person(f"{prefix}_joint_cola_factor", period)
            * _pia_ratio(
                person(f"{prefix}_pia_ratio_factor", period), adjust_pia_ratio
            ),
            1,
        )
        * person("social_security_across_the_board_factor", period)
        * person(f"{prefix}_payable_factor", period)
    )
    # The calculator applies the complete payment policy before its
    # earnings test. Its public route must not repeat any of those factors.
    return np.where(reported, reported_benefit, base)


def _pia_ratio(factor, adjust):
    return factor if adjust is None else adjust(factor)


def _first_entitled_month(person, period, component):
    """First month of the period year with entitlement (13 if none)."""
    prefix = f"social_security_{component}"
    year = period.start.year
    entitlement_year = person(f"{prefix}_entitlement_year", period)
    entitlement_month = np.clip(
        person(f"{prefix}_entitlement_month", period), 1, MONTHS_IN_YEAR
    )
    # An entitlement year of zero means the date was not supplied, so the
    # benefit is treated as payable for the whole year.
    return np.select(
        [entitlement_year == year, entitlement_year > year],
        [entitlement_month, MONTHS_IN_YEAR + 1],
        1,
    )


def government_pension_offsets(person, period):
    """Annual Government Pension Offset borne by dependents and survivors benefits.

    42 U.S.C. 402(k)(5)(A) reduces the benefit for each month, but not below
    zero, by the monthly offset. Each benefit is treated as paid evenly from
    its first month of entitlement in the year through December. A spouse's
    benefit ends when the worker dies (402(b)(1)(F)) and only one of these
    benefits is paid for a month (402(k)(2)(B)), so when a survivor's benefit
    begins later in the year, the dependents benefit is treated as ending the
    month before. In any month both are payable, the dependents benefit bears
    the offset first.
    """
    monthly_offset = person("ss_gpo_amount", period) / MONTHS_IN_YEAR
    if not np.any(monthly_offset > 0):
        no_offset = np.zeros_like(monthly_offset)
        return no_offset, no_offset
    dependents = benefit_with_levers(person, period, "dependents")
    survivors = benefit_with_levers(person, period, "survivors")
    dependents_start = _first_entitled_month(person, period, "dependents")
    survivors_start = _first_entitled_month(person, period, "survivors")
    dependents_end = np.where(
        (survivors > 0) & (survivors_start > dependents_start),
        survivors_start - 1,
        MONTHS_IN_YEAR,
    )
    dependents_months = np.maximum(dependents_end - dependents_start + 1, 0)
    survivors_months = MONTHS_IN_YEAR + 1 - survivors_start
    shared_months = np.maximum(
        dependents_end - np.maximum(dependents_start, survivors_start) + 1, 0
    )
    monthly_dependents = dependents / np.maximum(dependents_months, 1)
    monthly_survivors = survivors / np.maximum(survivors_months, 1)
    dependents_offset = dependents_months * np.minimum(
        monthly_dependents, monthly_offset
    )
    unabsorbed_offset = np.maximum(monthly_offset - monthly_dependents, 0)
    survivors_offset = shared_months * np.minimum(
        monthly_survivors, unabsorbed_offset
    ) + (survivors_months - shared_months) * np.minimum(
        monthly_survivors, monthly_offset
    )
    return dependents_offset, survivors_offset


def selected_reported_benefit(person, period, component):
    prefix = f"social_security_{component}"
    source = person(f"{prefix}_source", period)
    reported = source == SocialSecurityBenefitSource.reported
    amount = person(f"{prefix}_reported", period)
    if np.all(reported):
        return amount
    if component not in ("retirement", "survivors"):
        raise NotImplementedError(
            "The calculator supports own retirement and restricted survivor records"
        )
    calculator_source = person("ss_calculator_source", period)
    allowed = (
        ((SocialSecurityBenefitSource.supplied_ratio_survivor, "survivor"),)
        if component == "survivors"
        else (
            (SocialSecurityBenefitSource.supplied_aime, "aime"),
            (SocialSecurityBenefitSource.supplied_pia, "pia"),
        )
    )
    valid = reported.copy()
    for selector, calculator_mode in allowed:
        valid |= (source == selector) & (calculator_source == calculator_mode)
    if not np.all(valid):
        raise ValueError(
            "Public Social Security source must match the supported ss_calculator_source"
        )
    return np.where(reported, amount, person(f"ss_calculated_{component}", period))


def means_test_ever_enabled(policy, year):
    """Whether the COLA lever's means test is enabled on any date through the
    end of ``year``, read from ``policy`` (the lever's parameter node,
    ``gov.contrib.ssa.benefit_levers.cola``). An earlier withheld COLA
    remains in the payment level after the test is switched off, so the
    lever inspects the parameter's history, not just today."""
    return any(
        entry.instant_str <= f"{year}-12-31" and bool(entry.value)
        for entry in policy.means_test.enabled.values_list
    )


def reported_joint_cola_factor(person, period, parameters, component):
    prefix = f"social_security_{component}"
    reported = (
        person(f"{prefix}_source", period) == SocialSecurityBenefitSource.reported
    )
    if not np.any(reported):
        return 1
    year = period.start.year
    raw_policy = parameters.gov.contrib.ssa.benefit_levers.cola
    p = raw_policy(str(period.start))
    if not 1 <= p.effective_month <= 12:
        raise ValueError("COLA effective month must lie in [1, 12]")
    # An earlier withheld or adjusted COLA remains in the payment level after
    # a policy is switched off. Inspect the parameter history, not just today.
    active = any(
        entry.instant_str <= f"{year}-12-31"
        and (entry.value >= 0 if name == "alternative_rate" else bool(entry.value))
        for name in ("withholding_enabled", "pp_change", "alternative_rate")
        for entry in getattr(raw_policy, name).values_list
    )
    means_test_on = means_test_ever_enabled(raw_policy, year)
    active |= means_test_on
    if not active:
        return 1
    events = cola_events(parameters, year)
    first_year = person(f"{prefix}_first_cola_year", period)
    first_month = person(f"{prefix}_first_cola_month", period)
    entitlement_month = person(f"{prefix}_entitlement_month", period)
    if np.any(reported & ((first_month < 1) | (first_month > 12))) or np.any(
        reported & ((entitlement_month < 1) | (entitlement_month > 12))
    ):
        raise ValueError("Social Security input months must lie in [1, 12]")
    worker_year = person(f"{prefix}_worker_eligibility_year", period)
    worker_id = person(f"{prefix}_worker_id", period)
    shared_worker_year = person("social_security_worker_computation_year", period)
    # Links follow an explicitly supplied record basis, never a recipient-age
    # retirement assumption on an auxiliary/disability record.
    ids = person.ids
    known_workers = {str(identifier): i for i, identifier in enumerate(ids)}
    linked = worker_year.copy()
    for i, identifier in enumerate(worker_id):
        if not reported[i]:
            continue
        if str(identifier) in known_workers and identifier != "":
            worker_index = known_workers[str(identifier)]
            record_year = worker_year[worker_index] or shared_worker_year[worker_index]
            if linked[i] and record_year and linked[i] != record_year:
                raise ValueError(
                    "Conflicting supplied and linked worker computation years"
                )
            linked[i] = linked[i] or record_year
            if linked[i] == 0 and first_year[i] <= 0:
                raise ValueError("Linked worker requires an explicit eligibility year")
        elif identifier != "":
            raise ValueError("Social Security worker_id does not identify a person")
    entitlement = person(f"{prefix}_entitlement_year", period)
    from policyengine_us.tools.social_security.means_test import (
        component_eligibility_year,
        component_receipt_month,
        component_receipt_year,
        component_withholding,
        indexed_cola_rate,
    )

    # A5's manual channel needs no calculator or tax-history inputs. Keep
    # calculated rows outside population validation when E3 has never applied.
    means_eligibility = receipt_year = receipt_month = None
    if means_test_on:
        means_eligibility = component_eligibility_year(person, period, component)
        receipt_year = component_receipt_year(person, period, component)
        receipt_month = component_receipt_month(person, period, component)
    age = person("age", period)
    if component == "retirement":
        eligibility = year - age + 62
        proxy = eligibility + (eligibility >= 1983)
    elif component == "survivors":
        eligibility = year - age + 60
        proxy = np.where(age >= 60, eligibility + (eligibility >= 1983), 1975)
    else:
        proxy = np.full(len(age), 1975)
    # Modern December COLAs first reach January checks in the next year.
    # For supplied historical entitlement dates, June-effective events are
    # included only once the recipient was entitled by that effective month.
    historical_first = np.where(
        (entitlement > 0) & (entitlement <= 1982),
        entitlement + (entitlement_month > 6),
        entitlement + 1,
    )
    # A retirement entitlement date can be a late claim. It must not discard
    # the COLAs accrued since eligibility at 62.
    recipient_origin = (
        proxy
        if component == "retirement"
        else np.where(entitlement > 0, historical_first, proxy)
    )
    inferred = np.where(linked > 0, linked + (linked >= 1983), recipient_origin)
    first_year = np.where(first_year > 0, first_year, inferred)
    result = np.ones(len(age))
    for event in events:
        payment_year, month = event["payment_year"], event["payment_month"]
        exposed = (first_year < payment_year) | (
            (first_year == payment_year) & (first_month <= month)
        )
        exposed &= reported
        if not np.any(exposed):
            continue
        validate_cola_rounding_rule(event["rounding_rule"])
        policy = raw_policy(f"{payment_year}-01-01")
        effective = event["effective_date"]
        applies = (
            (
                effective
                >= f"{int(policy.effective_year):04d}-{int(policy.effective_month):02d}-01"
            )
            if policy.effective_year
            else payment_year >= policy.start_year
        )
        applies &= not policy.end_year or payment_year <= policy.end_year
        baseline = event["rate"]
        alternative = policy.alternative_rate
        if (
            not np.isfinite(policy.pp_change)
            or not np.isfinite(alternative)
            or (alternative < 0 and alternative != -1)
        ):
            raise ValueError(
                "COLA change must be finite; alternative rate must be nonnegative or -1"
            )
        index_rate = (
            indexed_cola_rate(
                person,
                period,
                parameters,
                component,
                payment_year,
                baseline,
                eligibility_year=means_eligibility,
                receipt_year=receipt_year,
                receipt_month=receipt_month,
            )
            if policy.means_test.enabled
            else baseline
        )
        rate = (
            (alternative if alternative >= 0 else index_rate) + policy.pp_change
            if applies
            else index_rate
        )
        withheld = (
            component_withholding(
                person,
                payment_year,
                parameters,
                component,
                eligibility_year=means_eligibility,
                receipt_year=receipt_year,
                receipt_month=receipt_month,
                use_explicit=True,
            )
            if policy.means_test.enabled
            else (
                person(f"{prefix}_cola_withheld", payment_year)
                if policy.withholding_enabled
                else False
            )
        )
        multiplier = cola_event_multiplier(baseline, rate - baseline, withheld)
        result *= np.where(exposed, multiplier, 1)
    return result
