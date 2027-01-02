from policyengine_us.model_api import *

# Spousal shares can include fractions of a cent. Recombine care benefits
# and entered taxable benefits, but recover modeled Social Security from
# the return before allocation loses cents.
SPLIT_BETWEEN_SPOUSES = ("taxable_social_security", "taxable_dependent_care_benefits")


class me_529_plan_subtraction_agi_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Federal AGI does not exceed the limit for Maine's 529 plan subtraction"
    definition_period = YEAR
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5122.html",  # 2(YY)
        "https://legislature.maine.gov/legis/bills/bills_122nd/chapters/PUBLIC519-176.asp",
    )
    defined_for = StateCode.ME

    def formula_2015(tax_unit, period, parameters):
        p = parameters(period).gov.states.me.tax.income.agi.subtractions.plan_529
        status = tax_unit("filing_status", period)
        limit = p.agi_limit[status]
        if period.start.year == 2015:
            # The 2015 text does not identify surviving spouses. Allow only
            # income that qualifies under either possible limit.
            surviving = status == status.possible_values.SURVIVING_SPOUSE
            limit = where(surviving, p.agi_limit.SINGLE, limit)
        # Do not replace an entered federal total with its missing parts. Only
        # an entry for this year stands in for the model's own income.
        supplied = any(
            has_input_for_period(tax_unit.simulation, name, period)
            for name in (
                "adjusted_gross_income",
                "irs_gross_income",
                "irs_employment_income",
            )
        )
        agi = tax_unit("adjusted_gross_income", period).astype(np.float64)
        if supplied or parameters(period).gov.contrib.ubi_center.basic_income.taxable:
            return np.round(agi, 2) <= limit

        # A stored amount near $200,000 is up to 0.8 cents off, so a couple one
        # cent over the limit can read as exactly at it. Work out the same AGI
        # from each person's yearly amounts, each rounded to the cent. An
        # amount split between the spouses is rounded once for the return.
        person = tax_unit.members

        def stored(name):
            return add(person, period, [name]).astype(np.float64)

        def cents(name):
            return np.round(stored(name), 2)

        # Even where float32 spacing exceeds a cent, wages are certain
        # if neither adjacent cent maps to the same stored value.
        def unique_cents(amount):
            value = amount.astype(np.float32)
            return ((amount - 0.01).astype(np.float32) != value) & (
                (amount + 0.01).astype(np.float32) != value
            )

        stored_wages = stored("employment_income")
        wages = np.round(stored_wages, 2)
        unique_wages = unique_cents(wages)
        wages_known = unique_wages
        gross_income = -cents("excluded_medicaid_waiver_payments")
        split_income = np.zeros_like(wages)
        filer = ~person("is_tax_unit_dependent", period)
        taxable_ss = 0
        use_return = not any(
            has_input_for_period(tax_unit.simulation, name, period)
            for name in ("taxable_social_security", "tax_unit_taxable_social_security")
        )
        largest = np.zeros_like(wages)
        for source in parameters(period).gov.irs.gross_income.sources:
            if source in SPLIT_BETWEEN_SPOUSES:
                amount = max_(0, stored(source))
                if source == "taxable_social_security" and use_return:
                    # At the income limit, IRC 86(a)(2)(B) generally caps
                    # taxable benefits. Round half up once on the joint cents.
                    rate = parameters(period).gov.irs.social_security.taxability.rate
                    benefits = tax_unit.sum(
                        filer * np.round(stored("social_security") * 100)
                    )
                    cap = np.floor(benefits * rate.additional.benefit_cap + 0.5) / 100
                    total = tax_unit("tax_unit_taxable_social_security", period).astype(
                        np.float64
                    )
                    taxable_ss = where(abs(cap - total) < 0.02, cap, np.round(total, 2))
                else:
                    split_income = split_income + amount
            elif source == "irs_employment_income":
                contributions = cents("pre_tax_contributions")
                pay = max_(0, wages - contributions)
                gross_income = gross_income + pay
                wages_known = wages_known & unique_cents(pay)
                continue
            else:
                amount = max_(0, cents(source))
                gross_income = gross_income + amount
            largest = max_(largest, amount)
        deductions = tax_unit("above_the_line_deductions", period).astype(np.float64)
        agi_to_the_cent = np.round(
            tax_unit.sum(filer * gross_income)
            + np.round(tax_unit.sum(filer * split_income), 2)
            + taxable_ss
            - np.round(deductions, 2),
            2,
        )
        other_known = np.spacing(tax_unit.max(largest).astype(np.float32)) < 0.01
        cents_known = tax_unit.all(wages_known) & other_known
        fallback = np.round(agi, 2) <= limit
        if period.start.year == 2015:
            # Below two cents of spacing, only the next cent can be higher
            # and still store as the observed wage. Require a cent match
            # for every filer before applying the inclusive limit at equality.
            observed = stored_wages.astype(np.float32)
            bounded = (np.spacing(abs(observed)) < 0.02) & (
                wages.astype(np.float32) == observed
            )
            higher = (wages + 0.01).astype(np.float32) == observed
            upper_wages = where(higher, wages + 0.01, wages)
            upper_pay = max_(0, upper_wages - contributions)
            extra_pay = np.round(tax_unit.sum(filer * (upper_pay - pay)), 2)
            ambiguous = ~tax_unit.all(~filer | unique_wages)
            safe = ambiguous & other_known & tax_unit.all(~filer | bounded)
            fallback = (agi_to_the_cent < limit) | (
                (agi_to_the_cent == limit) & safe & (extra_pay == 0)
            )
        return where(cents_known, agi_to_the_cent <= limit, fallback)
