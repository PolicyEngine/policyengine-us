from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.slspc.aca_ptc_slcsp import (
    benchmark_premium,
)


def coverage_family_share(tax_unit, period, parameters, member, enrolled):
    family_benchmark = tax_unit("aca_ptc_slcsp", period)
    other_benchmark = benchmark_premium(tax_unit, period, parameters, ~member, enrolled)
    total = family_benchmark + other_benchmark
    return np.divide(family_benchmark, total, out=np.zeros_like(total), where=total > 0)


class aca_ptc_coverage_family_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Selected Marketplace plan premium allocated to the coverage family"
    unit = USD
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/cfr/text/26/1.36B-3#d_1"
    documentation = (
        "The enrollment premiums for the premium tax credit's lesser-of test "
        "(26 CFR 1.36B-3(d)(1)(i)). The model prices one policy per tax unit. "
        "When it also covers enrollees outside the tax family, 26 CFR "
        "1.36B-3(h)(1) allocates the premium 'in proportion to the premiums "
        "for each taxpayer's applicable benchmark plan': the coverage family's "
        "benchmark (aca_ptc_slcsp) over that plus the benchmark of the other "
        "enrollees, priced as one family of their own. The whole premium is "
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
        premium = max_(0, tax_unit("selected_marketplace_plan_premium_proxy", period))
        person = tax_unit.members
        enrolled = person("is_aca_marketplace_enrollee", period)
        member = person("is_aca_tax_family_member", period)
        any_enrollee_covered = tax_unit.any(enrolled & member)
        # A premium supplied without enrollment: the supplied premium shows
        # that someone enrolled, so when the model finds no enrollee it is
        # the tax family's.
        sim = tax_unit.simulation
        months = period.get_subperiods(MONTH)
        premium_supplied = has_input_for_period(
            sim, "selected_marketplace_plan_premium_proxy", period
        ) or any(
            has_input_for_period(
                sim, "monthly_selected_marketplace_plan_premium_proxy", month
            )
            for month in months
        )
        premium_without_enrollment = premium_supplied and not has_input_for_period(
            sim, "is_aca_marketplace_enrollee", period
        )
        no_enrollee_found = (
            premium_without_enrollment & ~tax_unit.any(enrolled) & tax_unit.any(member)
        )
        every_enrollee_covered = ~tax_unit.any(enrolled & ~member)
        if every_enrollee_covered.all():
            # No tax unit has an enrollee outside its tax family, so no
            # premium is allocated and the monthly benchmarks below are not
            # needed (as in aca_magi).
            return where(any_enrollee_covered | no_enrollee_found, premium, 0)
        monthly_premiums = [
            max_(0, tax_unit("monthly_selected_marketplace_plan_premium_proxy", month))
            for month in months
        ]
        annual_proxy = sum(monthly_premiums)
        allocated_share = 0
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
            share = coverage_family_share(tax_unit, month, parameters, member, enrolled)
            allocated_share += month_weight * share
        return where(
            any_enrollee_covered,
            premium * where(every_enrollee_covered, 1, allocated_share),
            where(no_enrollee_found, premium, 0),
        )
