from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


class pa_ccw(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Pennsylvania Child Care Works benefit amount"
    definition_period = MONTH
    defined_for = "pa_ccw_eligible"
    reference = (
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter3042/055_3042.pdf#page=10",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter3042/055_3042.pdf#page=32",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/docs/documents/ocdel/c_263528.pdf#page=4",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.pa.dhs.ccw
        copay = spm_unit("pa_ccw_copay", period)
        maximum_monthly_payment = add(
            spm_unit, period, ["pa_ccw_maximum_monthly_payment"]
        )
        pre_subsidy_childcare_expenses = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        capped_expenses = min_(pre_subsidy_childcare_expenses, maximum_monthly_payment)
        year = period.this_year
        charge_name = "pre_subsidy_childcare_expenses"
        person = spm_unit.members
        minimum_cents = np.rint(p.min_dept_payment * 100 * WEEKS_IN_YEAR)
        # Manual 305.4.1: the lesser of the provider's rate and the MCCA, for
        # each child. The first whole month under Chapter 3042 is January 2024.
        # An equal split of the family's bill says nothing about one child.
        # With a blank family total, use the charges reported for the children.
        if period.start.year >= 2024 and has_input_for_period(
            person.simulation, charge_name, year
        ):
            charges = np.rint(person(charge_name, year).astype(np.float64) * 100)
            bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
            total = np.rint(bill.astype(np.float64) * 100)
            in_care = person("pa_ccw_eligible_child", year) & (
                person("childcare_attending_days_per_month", year) > 0
            )
            # Inputs span all families. Each family is judged by its own.
            priced = reports_childcare_charge(person, year)
            missing = in_care & ~priced
            remainder = total - spm_unit.sum(charges)
            # One blank price is determined even when the remainder is zero.
            infer = (
                (total > 0)
                & (remainder >= 0)
                & (spm_unit.sum(missing) == 1)
                & spm_unit.any(in_care & priced)
            )
            inferred = missing & spm_unit.project(infer)
            charges = where(inferred, spm_unit.project(remainder), charges)
            maximum = person("pa_ccw_maximum_monthly_payment", period)
            maximum_cents = np.rint(maximum.astype(np.float64) * 100 * MONTHS_IN_YEAR)
            add_on = "pa_ccw_daily_add_on"
            reported = has_input_for_period(person.simulation, add_on, period) & (
                ~np.signbit(person(add_on, period))
            )
            # A billed sibling outside the age limit contributes zero.
            # A reported award belongs to its child even if another
            # child's supplement is unknown.
            award = (person(add_on, period) > 0) & in_care
            sibling = person("is_child", year) & ~person("pa_ccw_eligible_child", year)
            known = (
                (total > 0)
                & (spm_unit.sum(charges) == total)
                & (
                    spm_unit.any(award)
                    | spm_unit.all((charges <= maximum_cents) | reported | sibling)
                )
                & spm_unit.all(
                    where(
                        in_care,
                        priced | inferred,
                        (charges == 0) | sibling,
                    )
                )
            )
            child_amount = min_(charges / 100 / MONTHS_IN_YEAR, maximum)
            # With incomplete bills retain the pooled base, but never lend
            # another child the unused part of a priced child's award.
            days = person("childcare_attending_days_per_month", year)
            base = person("pa_ccw_market_rate", period).astype(np.float64) * days
            base_cents = np.rint(base * 100 * MONTHS_IN_YEAR)
            unused = where(
                award & reports_childcare_charge(person, year),
                max_(maximum_cents - max_(charges, base_cents), 0),
                0,
            )
            capped_expenses = min_(
                capped_expenses,
                maximum_monthly_payment - spm_unit.sum(unused) / 100 / MONTHS_IN_YEAR,
            )
            covered = spm_unit.sum(child_amount)
            # Section 3042.92(c) applies to each provider. Different types
            # identify separate providers. A positive family copayment has
            # no provider assignment in the inputs.
            provider = person("pa_ccw_provider_type", period)
            payable = np.zeros_like(covered)
            for category in provider.possible_values:
                amount = spm_unit.sum(child_amount * (provider == category))
                cents = np.rint(amount * 100 * MONTHS_IN_YEAR)
                payable += where(cents >= minimum_cents, amount, 0)
            covered = where(copay == 0, payable, covered)
            # A family total of zero is a blank. The charges entered for the
            # children are then the bill, each up to that child's own maximum.
            alone = (total == 0) & (spm_unit.sum(charges) > 0)
            capped_expenses = where(
                alone,
                covered,
                where(known, min_(capped_expenses, covered), capped_expenses),
            )
        benefit = max_(capped_expenses - copay, 0)
        # Section 3042.92(c) pays nothing below $5 a week. Compare the year in
        # whole cents, so that exactly $260 is paid.
        yearly_cents = np.rint(benefit.astype(np.float64) * 100 * MONTHS_IN_YEAR)
        return where(yearly_cents >= minimum_cents, benefit, 0)
