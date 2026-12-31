from policyengine_us.model_api import *


class nd_renters_refund_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "North Dakota Renter's Refund income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://ndlegis.gov/cencode/t57c02.pdf#page=16",
        # SB 2402 (2009), subsection 5(c): the same definition of income, "from
        # all sources, including the income of any dependent", in earlier years.
        "https://ndlegis.gov/assembly/61-2009/regular/bill-text/JCBF0400.pdf#page=3",
        # PDF pages 2, 7 (items 13, 37).
        "https://www.tax.nd.gov/sites/www/files/documents/guidelines/homestead-veterans-renters/credits-for-nd-homeowners-renters-guideline.pdf#page=2",
        # SFN 24777 (10-2025), lines 7 and 8 and the instructions for lines
        # 4 to 10, PDF pages 1-2.
        "https://www.tax.nd.gov/sites/www/files/documents/forms/homestead-disabled-renters/renters-refund-application.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/p502--2025.pdf#page=8",
    )
    defined_for = StateCode.ND

    documentation = (
        "Renter refund income: the listed income sources, less the parts of "
        "market income that federal law excludes and the unreimbursed medical "
        "costs actually paid, and at least zero. The model removes excluded "
        "parts of each person's market income components "
        "(nd_renters_refund_federally_excluded_income) and federal exclusions "
        "deducted above the line (excluded_deductions). It subtracts each "
        "exclusion from the tax unit's income that holds it. For Puerto Rico "
        "and American Samoa income, it subtracts the exclusion from market "
        "income before losses. Social security counts in full. "
        "Capital gains count only as a net gain (net_gain_components): the "
        "applicant's and spouse's gains and losses net together, each "
        "dependent's net separately, and a net loss counts as zero, since the "
        "renter's refund application counts net gains from the sale of "
        "property and has no line for a loss (SFN 24777). "
        "The paid-cost base restores the self-employed premiums excluded from "
        "the federal subtotal: by the federal formula, or as supplied with a "
        "caller's subtotal in itemized_medical_expenses_applied_exclusion. For "
        "a supplied subtotal, include an explicit applied exclusion if any "
        "premiums were already deducted. Premium inputs record the payer, "
        "including family coverage regardless of whom it covers. Under "
        "NDCC 57-02-08.1(5)(c), the formula restores the applicant's "
        "dependents' health premiums and the other bills they paid "
        "(tax_unit_dependent_paid_other_medical_expenses) to a derived "
        "subtotal or a supplied subtotal identified by "
        "itemized_medical_expenses_is_schedule_a. "
        "A positive applied exclusion alone does not establish that dependent "
        "payments are omitted. A supplied subtotal defaults to including those "
        "payments. The itemized_medical_expenses_filer_only input also restores "
        "dependent-paid health premiums when a supplied subtotal excludes "
        "those premiums. Under NDCC 57-02-08.1(5)(c)-(d), include unreimbursed "
        "Medicare Part B premiums as medical expenses and count gross Social "
        "Security benefits, so withheld premiums are deducted only once."
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nd.tax.property.renters_refund
        # NDCC 57-02-08.1(5)(c) excludes "any amount excluded from income by
        # federal or state law with the exception of income from social
        # security benefits". market_income counts wages before payroll
        # deductions and the tax-exempt parts of several sources in full, so
        # subtract the parts federal law excludes. Social security stays whole.
        person_exclusions = add(
            tax_unit, period, ["nd_renters_refund_federally_excluded_income"]
        )
        # The model deducts some federal exclusions above the line, so
        # market_income still holds the income they exclude. Each comes out of
        # the income that holds it, summed over the tax unit, because a
        # household may record savings bond interest spent on higher education
        # (IRC 135) on the student and employer adoption assistance (IRC 137)
        # on the child: savings bond interest out of the interest North Dakota
        # counts, and adoption assistance out of wages after payroll
        # deductions. Income from Puerto Rico and American Samoa (IRC 933,
        # 931) can sit in any component, so it comes out of market income
        # before losses, less the other exclusions. None of them comes out of
        # social security, and a loss elsewhere in the unit keeps none of them
        # in.
        holders = {
            "us_bonds_for_higher_ed": max_(
                add(tax_unit, period, ["interest_income"])
                - add(tax_unit, period, ["tax_exempt_interest_income"]),
                0,
            ),
            "qualified_adoption_assistance_expense": max_(
                add(tax_unit, period, ["irs_employment_income"]), 0
            ),
        }
        deducted_exclusions = 0
        without_holder = 0
        for name in above_the_line(parameters, period, p.excluded_deductions):
            excluded = max_(add(tax_unit, period, [name]), 0)
            if name in holders:
                deducted_exclusions = deducted_exclusions + min_(
                    excluded, holders[name]
                )
            else:
                without_holder = without_holder + excluded
        # Market income before losses: each person's components, each at
        # zero or more.
        person = tax_unit.members
        # The federal exclusion helper restores taxable care benefits only
        # up to each person's payroll deductions. Count the rest as income
        # under NDCC 57-02-08.1(5)(c), including a dependent's own line 26.
        payroll_gap = max_(
            person("employment_income", period)
            - person("irs_employment_income", period),
            0,
        )
        extra_benefits = tax_unit.sum(
            max_(person("taxable_dependent_care_benefits", period) - payroll_gap, 0)
        )
        income_before_losses = 0
        for component in p.market_income_components:
            income_before_losses = income_before_losses + max_(
                person(component, period), 0
            )
        income_left = max_(
            tax_unit.sum(income_before_losses)
            - person_exclusions
            - deducted_exclusions,
            0,
        )
        deducted_exclusions = deducted_exclusions + min_(without_holder, income_left)
        # SFN 24777 counts "net gains from the sale of property" (instructions
        # for lines 4 to 9) and has no line for a loss. Line 7 takes the
        # applicant's and spouse's capital gains together, and line 8 each
        # dependent's income. market_income keeps a net loss, so add it back:
        # the filers' combined net loss and each dependent's own.
        net_gains = add(person, period, p.net_gain_components)
        is_dependent = person("is_tax_unit_dependent", period)
        filers_net_gain = tax_unit.sum(where(is_dependent, 0, net_gains))
        dependents_net_losses = tax_unit.sum(
            where(is_dependent, max_(-net_gains, 0), 0)
        )
        net_losses = max_(-filers_net_gain, 0) + dependents_net_losses
        # Restore premiums excluded from the federal subtotal (computed, or
        # supplied with a caller's subtotal).
        applied_exclusion = tax_unit(
            "itemized_medical_expenses_applied_exclusion", period
        )
        medical_expenses = (
            tax_unit("itemized_medical_expenses", period) + applied_exclusion
        )
        # The application instructions say to exclude Medicare from line 10
        # and line 4 reports Social Security net of Medicare. NDCC
        # 57-02-08.1(5)(c)-(d) instead counts gross benefits and deducts actual
        # unreimbursed medical costs; guideline item 13 and Pub. 502 p. 8
        # include Part B. Keep Part B in both the filer subtotal and the
        # restored dependent premiums, including direct-pay premiums.
        # NDCC 57-02-08.1(5)(c) includes costs paid by the applicant or their
        # dependents. Restore only payments omitted from the subtotal.
        dependent_premiums = tax_unit.sum(
            where(
                is_dependent,
                person("medical_expense_health_insurance_premiums", period),
                0,
            )
        )
        dependent_other_expenses = tax_unit(
            "tax_unit_dependent_paid_other_medical_expenses", period
        )
        if has_input_for_period(
            tax_unit.simulation, "itemized_medical_expenses", period
        ):
            # A reported exclusion does not establish whether dependent
            # payments were omitted. Either marker identifies a supplied
            # subtotal that omits dependent-paid health premiums.
            schedule_a = tax_unit("itemized_medical_expenses_is_schedule_a", period)
            filer_only = tax_unit("itemized_medical_expenses_filer_only", period)
            dependent_premiums = where(schedule_a | filer_only, dependent_premiums, 0)
            # Only the Schedule A marker says that the subtotal also omits the
            # other bills dependents paid.
            dependent_other_expenses = where(schedule_a, dependent_other_expenses, 0)
        medical_expenses = (
            medical_expenses + dependent_premiums + dependent_other_expenses
        )
        return max_(
            add(tax_unit, period, p.income_sources)
            + extra_benefits
            + net_losses
            - person_exclusions
            - deducted_exclusions
            - medical_expenses,
            0,
        )
