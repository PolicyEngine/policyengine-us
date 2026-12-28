from policyengine_us.model_api import *

# Amounts of the return that the model splits between the spouses by their
# share, so that a spouse's part need not be a whole number of cents.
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

        wages = cents("employment_income")
        gross_income = -cents("excluded_medicaid_waiver_payments")
        split_income = np.zeros_like(wages)
        largest = wages
        for source in parameters(period).gov.irs.gross_income.sources:
            if source in SPLIT_BETWEEN_SPOUSES:
                amount = max_(0, stored(source))
                split_income = split_income + amount
            elif source == "irs_employment_income":
                amount = max_(0, wages - cents("pre_tax_contributions"))
                gross_income = gross_income + amount
            else:
                amount = max_(0, cents(source))
                gross_income = gross_income + amount
            largest = max_(largest, amount)
        filer = ~person("is_tax_unit_dependent", period)
        deductions = tax_unit("above_the_line_deductions", period).astype(np.float64)
        agi_to_the_cent = np.round(
            tax_unit.sum(filer * gross_income)
            + np.round(tax_unit.sum(filer * split_income), 2)
            - np.round(deductions, 2),
            2,
        )
        # When adjacent cents share a stored value, retain the prior result
        # at the boundary (no subtraction in 2015, federal AGI from 2023).
        cents_known = np.spacing(tax_unit.max(largest).astype(np.float32)) < 0.01
        fallback = np.round(agi, 2) <= limit
        if period.start.year == 2015:
            fallback = agi_to_the_cent < limit
        return where(cents_known, agi_to_the_cent <= limit, fallback)
