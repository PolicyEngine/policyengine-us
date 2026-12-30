from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.eligibility.is_aca_coverage_family_member import (
    in_ptc_coverage_family,
)
from policyengine_us.variables.gov.aca.ptc.monthly_selected_marketplace_plan_premium_proxy import (
    unconditional_monthly_selected_marketplace_plan_premium,
)
from policyengine_us.variables.gov.aca.ptc.selected_marketplace_plan_premium_proxy import (
    counted_monthly_plan_premiums,
)
from policyengine_us.variables.gov.aca.slspc.aca_ptc_slcsp import (
    benchmark_premium,
)


def coverage_family_share(
    tax_unit, month, parameters, member, enrolled, *, monthly_quote=False
):
    sim = tax_unit.simulation
    # Both benchmarks price Marketplace enrollees, so they split the same
    # policy; in Vermont aca_ptc_slcsp can count supplied premium payers
    # instead, as slcsp does. A supplied aca_ptc_slcsp is the tax family's
    # applicable benchmark. It is compared with the other enrollees'
    # benchmark only if the age-zero price behind that one is supplied
    # too. Otherwise the model's own prices give both sides, so that a
    # supplied price is never set against a default one.
    coverage_family_benchmark = benchmark_premium(
        tax_unit, month, parameters, member, enrolled
    )
    if has_input_for_period(sim, "aca_ptc_slcsp", month):
        supplied = tax_unit("aca_ptc_slcsp", month)
        if has_input_for_period(sim, "slcsp_age_0", month) or (
            monthly_quote
            and has_input_for_period(
                sim, "slcsp_age_curve_amount_person_uncapped", month
            )
        ):
            coverage_family_benchmark = supplied
        else:
            coverage_family_benchmark = where(
                coverage_family_benchmark > 0, coverage_family_benchmark, supplied
            )
    other_benchmark = benchmark_premium(tax_unit, month, parameters, ~member, enrolled)
    total = coverage_family_benchmark + other_benchmark
    return np.divide(
        coverage_family_benchmark,
        total,
        out=np.zeros_like(total),
        where=total > 0,
    )


def coverage_family_selected_plan_premium(
    tax_unit,
    period,
    parameters,
    *,
    use_enrollment_gate: bool = True,
    monthly: bool = False,
    take_up_variable: str = "takes_up_aca_if_eligible",
    include_active_price_response_draws: bool = False,
):
    """Allocate the selected Marketplace plan premium to the PTC coverage family.

    With monthly=True, return the allocated premiums of the entered months for
    use after assignment, preserving any supplied annual selected premium.

    When ``use_enrollment_gate`` is False, derived monthly plan quotes use
    ``<take_up_variable> & pays_marketplace_premium`` instead of
    ``enrolls_in_aca_marketplace``, keeping the calculation acyclic for
    reforms and subsidy checks that feed into ``enrolls_in_aca_marketplace``.
    """
    sim = tax_unit.simulation
    if (
        not monthly
        and not use_enrollment_gate
        and has_input_for_period(sim, "aca_ptc_coverage_family_premium", period)
    ):
        return tax_unit("aca_ptc_coverage_family_premium", period)
    months = period.get_subperiods(MONTH)
    annual_supplied = has_input_for_period(
        sim, "selected_marketplace_plan_premium_proxy", period
    )
    monthly_supplied = [
        has_input_for_period(
            sim, "monthly_selected_marketplace_plan_premium_proxy", month
        )
        for month in months
    ]
    premium_supplied = annual_supplied or any(monthly_supplied)
    if monthly:
        # Callers match the entered months with the months left after family
        # Medicaid, so a supplied annual premium belongs to those months. Don't
        # ask for the other months' prices, which some years don't have.
        months = [m for m, supplied in zip(months, monthly_supplied) if supplied]
        monthly_supplied = [True] * len(months)
        if not months:
            return {}

    person = tax_unit.members
    enrolled = person("is_aca_marketplace_enrollee", period)
    tax_family = person("is_aca_tax_family_member", period)
    member = in_ptc_coverage_family(person, period)
    any_enrollee_covered = tax_unit.any(enrolled & member)

    if use_enrollment_gate:
        premium = tax_unit("selected_marketplace_plan_premium_proxy", period)
        monthly_premiums = None
    else:
        takes_up = tax_unit(take_up_variable, period)
        if (
            include_active_price_response_draws
            and parameters(period).gov.simulation.aca_take_up_price_response.enabled
        ):
            takes_up = takes_up | (tax_unit("aca_take_up_draw", period) >= 0)
        pays_marketplace_premium = tax_unit.any(person("pays_aca_premium", period))
        fallback_mask = takes_up & pays_marketplace_premium
        monthly_premiums = [
            max_(0, tax_unit("monthly_selected_marketplace_plan_premium_proxy", month))
            if is_supplied
            else where(
                fallback_mask,
                unconditional_monthly_selected_marketplace_plan_premium(
                    tax_unit, month
                ),
                0,
            )
            for month, is_supplied in zip(months, monthly_supplied)
        ]
        premium = (
            tax_unit("selected_marketplace_plan_premium_proxy", period)
            if annual_supplied
            else np.sum(monthly_premiums, axis=0)
        )

    premium = max_(0, premium)
    # A premium supplied without enrollment: the supplied premium shows
    # that someone enrolled, so when the model finds no enrollee it is
    # the tax family's.
    premium_without_enrollment = premium_supplied and not has_input_for_period(
        sim, "is_aca_marketplace_enrollee", period
    )
    no_enrollee_found = (
        premium_without_enrollment & ~tax_unit.any(enrolled) & tax_unit.any(tax_family)
    )
    every_enrollee_covered = ~tax_unit.any(enrolled & ~member)
    if every_enrollee_covered.all() and not monthly:
        # No tax unit has an enrollee outside its tax family, so no
        # premium is allocated and the monthly benchmarks below are not
        # needed (as in aca_magi).
        return where(any_enrollee_covered | no_enrollee_found, premium, 0)

    if monthly_premiums is None:
        monthly_premiums = (
            [
                tax_unit("monthly_selected_marketplace_plan_premium_proxy", month)
                for month in months
            ]
            if monthly
            else counted_monthly_plan_premiums(tax_unit, period)
        )
    monthly_premiums = max_(0, np.stack(monthly_premiums))
    annual_proxy = monthly_premiums.sum(axis=0)
    allocated_share = 0
    allocated_months = {}
    for month, monthly_premium in zip(months, monthly_premiums):
        # Preserve a supplied annual premium while retaining the monthly
        # price pattern. With derived inputs this is the month's actual
        # selected premium divided by the annual selected premium.
        month_weight = np.divide(
            monthly_premium,
            annual_proxy,
            out=np.full_like(annual_proxy, 1 / len(months)),
            where=annual_proxy > 0,
        )
        if monthly:
            price = premium * month_weight if annual_supplied else monthly_premium
            if every_enrollee_covered.all():
                allocated_months[month] = where(
                    any_enrollee_covered | no_enrollee_found, price, 0
                )
                continue
        share = coverage_family_share(tax_unit, month, parameters, member, enrolled)
        if monthly:
            allocated_months[month] = where(
                any_enrollee_covered,
                price * where(every_enrollee_covered, 1, share),
                where(no_enrollee_found, price, 0),
            )
        else:
            allocated_share += month_weight * share
    if monthly:
        return allocated_months
    return where(
        any_enrollee_covered,
        premium * where(every_enrollee_covered, 1, allocated_share),
        where(no_enrollee_found, premium, 0),
    )


class aca_ptc_coverage_family_premium(Variable):
    value_type = float
    default_value = -1.0
    entity = TaxUnit
    label = "Selected Marketplace plan premium allocated to the coverage family"
    unit = USD
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/cfr/text/26/1.36B-3#d_1"
    documentation = (
        "Zero is a free policy. A missing input (-1) counts as zero in the "
        "annual cap. California from 2027 estimates missing prices by month. "
        "The enrollment premiums for the premium tax credit's lesser-of test "
        "(26 CFR 1.36B-3(d)(1)(i)). The model prices one policy per tax unit. "
        "When it also covers enrollees outside the coverage family (someone "
        "outside the tax family, or a supplied payer whose immigration status "
        "bars the credit, 26 U.S.C. 36B(e)(1)(A)), 26 CFR "
        "1.36B-3(h)(1) allocates the premium 'in proportion to the premiums "
        "for each taxpayer's applicable benchmark plan': the benchmark of the "
        "Marketplace enrollees in the tax family over that plus the benchmark "
        "of the other enrollees, each priced as one family of its own. A "
        "supplied aca_ptc_slcsp stands for the first if slcsp_age_0 is "
        "supplied too. Otherwise the model's own prices give the split, which "
        "is the same for any price level, and the first "
        "equals aca_ptc_slcsp except in Vermont with supplied premium payers, "
        "where aca_ptc_slcsp counts the payers as slcsp does; the split keeps "
        "to enrollment on both sides. The whole premium is "
        "the coverage family's when every enrollee is in it, and none is when "
        "no enrollee is. Each month's share is applied to that month's "
        "premium before summing, including for bronze plans. A supplied annual "
        "selected premium is distributed in proportion to the monthly "
        "selected-plan premium proxies, or evenly if those are unavailable. "
        "A supplied premium (annual, or for any month) for a tax unit in "
        "which the model finds no "
        "enrollee, with enrollment not supplied, is the tax family's, as it "
        "was before enrollment was modeled; a tax unit with no tax family "
        "gets none of it."
    )

    def formula(tax_unit, period, parameters):
        return coverage_family_selected_plan_premium(
            tax_unit, period, parameters, use_enrollment_gate=True
        )
