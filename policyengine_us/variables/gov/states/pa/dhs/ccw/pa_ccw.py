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
        add_on = "pa_ccw_daily_add_on"
        has_awards = has_input_for_period(person.simulation, add_on, period)
        if period.start.year >= 2024 and has_awards:
            # A total alone cannot show how much of a child's supplement
            # the family uses. Keep the pooled base until bills are known.
            days = person("childcare_attending_days_per_month", year)
            base = person("pa_ccw_market_rate", period).astype(np.float64) * days
            capped_expenses = where(
                spm_unit.any(person(add_on, period) > 0),
                min_(pre_subsidy_childcare_expenses, spm_unit.sum(base)),
                capped_expenses,
            )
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
            # Keep the pooled bill for a child claimed elsewhere or a
            # thirteenth birthday between redeterminations (3042.11(c)).
            age = person("age", year)
            child_limit = p.eligibility.age_threshold.child
            role_only = (age < child_limit) & ~person("is_tax_unit_dependent", year)
            turned_13 = (
                person.spm_unit("pa_ccw_enrolled", period)
                & (age >= child_limit)
                & (age < child_limit + 1)
            )
            sibling = (
                person("is_child", year)
                & ~person("pa_ccw_eligible_child", year)
                & ~role_only
                & ~turned_13
            )
            # A sibling with unpriced care may share the remainder.
            infer = (
                (total > 0)
                & (remainder >= 0)
                & (spm_unit.sum(missing) == 1)
                & spm_unit.any(in_care & priced)
                & ~spm_unit.any(
                    sibling
                    & ~priced
                    & (person("childcare_attending_days_per_month", year) > 0)
                )
            )
            inferred = missing & spm_unit.project(infer)
            charges = where(inferred, spm_unit.project(remainder), charges)
            maximum = person("pa_ccw_maximum_monthly_payment", period)
            maximum_cents = np.rint(maximum.astype(np.float64) * 100 * MONTHS_IN_YEAR)
            reported = has_awards & ~np.signbit(person(add_on, period))
            # A billed sibling outside the age limit contributes zero.
            # One child's award cannot settle a sibling's over-limit bill.
            known = (
                (total > 0)
                & (spm_unit.sum(charges) == total)
                & spm_unit.all((charges <= maximum_cents) | reported | sibling)
                & spm_unit.all(
                    where(
                        in_care,
                        priced | inferred,
                        (charges == 0) | sibling,
                    )
                )
            )
            child_amount = min_(charges / 100 / MONTHS_IN_YEAR, maximum)
            covered = spm_unit.sum(child_amount)
            # Section 3042.92(c) applies to each provider. Different types
            # identify separate providers. A positive family copayment has
            # no provider assignment in the inputs.
            provider = person("pa_ccw_provider_type", period)
            # A combined ceiling equal to two part-time center rates can
            # represent two different prices. Section 305.4.1 needs both.
            split_center = np.zeros(person.count, dtype=bool)
            if has_awards:
                region = person.household("pa_ccw_region", year)
                age_group = person("pa_ccw_age_group", period)
                part_time = select(
                    [region == r for r in range(1, 20)],
                    [
                        getattr(p.rates, f"region_{r}").CENTER[age_group].PART_TIME
                        for r in range(1, 20)
                    ],
                )
                split_center = (
                    in_care
                    & (provider == provider.possible_values.CENTER)
                    & (person(add_on, period) > 0)
                    & (
                        maximum_cents
                        == np.rint(2 * part_time * days * MONTHS_IN_YEAR * 100)
                    )
                )
                known = known & ~spm_unit.any(split_center)
            payable = np.zeros_like(covered)
            for category in provider.possible_values:
                amount = spm_unit.sum(child_amount * (provider == category))
                cents = np.rint(amount * 100 * MONTHS_IN_YEAR)
                # With no total, two small bills of the same type do not
                # establish that any one provider meets the weekly minimum.
                qualifies = spm_unit.any(
                    (provider == category)
                    & (
                        min_(charges, maximum_cents)
                        >= where(split_center, 2, 1) * minimum_cents
                    )
                )
                payable += where(
                    (cents >= minimum_cents) & ((total > 0) | qualifies), amount, 0
                )
            covered = where(copay == 0, payable, covered)
            # A family total of zero is a blank. The charges entered for the
            # children are then the bill, each up to that child's own maximum.
            alone = (total == 0) & (spm_unit.sum(charges) > 0)
            capped_expenses = where(
                alone,
                covered,
                where(known, covered, capped_expenses),
            )
        benefit = max_(capped_expenses - copay, 0)
        # Section 3042.92(c) pays nothing below $5 a week. Compare the year in
        # whole cents, so that exactly $260 is paid.
        yearly_cents = np.rint(benefit.astype(np.float64) * 100 * MONTHS_IN_YEAR)
        return where(yearly_cents >= minimum_cents, benefit, 0)
