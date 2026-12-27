from policyengine_us.model_api import *


class tax_unit_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Itemizes tax deductions"
    unit = USD
    documentation = "Whether tax unit elects to itemize deductions rather than claim the standard deduction."
    definition_period = YEAR
    reference = (
        # 26 U.S.C. 63(e) lets the taxpayer elect to itemize. Under 63(b), an
        # individual who does not elect takes the standard deduction.
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title26-section63&num=0&edition=prelim",
        "https://interactive.marylandtaxes.gov/Individuals/iFile_ChooseForm/PriorYearForms/Resident_Booklet_2022.pdf#page=5",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs
        # The deductions only an itemizer takes.
        itemizer_only = [
            deduction
            for deduction in p.deductions.deductions_if_itemizing
            if deduction not in p.deductions.deductions_if_not_itemizing
        ]
        if not itemizer_only:
            # A reform has removed itemized deductions, so there is nothing to
            # elect, and 26 U.S.C. 63(b) gives everyone the standard deduction.
            return np.zeros(tax_unit.count, dtype=bool)
        # Without the usual total on the list, a reform has replaced what an
        # itemizer deducts.
        choice_is_replaced = "itemized_taxable_income_deductions" not in itemizer_only
        may_itemize = True
        limitation = p.deductions.itemized.limitation
        if choice_is_replaced or "charitable_contributions_ald" in p.ald.deductions:
            # In 2020 a unit that does not itemize deducts charitable
            # contributions above the line (26 U.S.C. 62(a)(22)), so adjusted
            # gross income depends on the choice, and with it the itemized
            # deductions it limits (the medical floor, the charitable
            # ceiling) and any standard deduction that phases out with it.
            # Each comes from the branch that makes that choice (the ones
            # that also give the tax liabilities compared below). A reform that
            # replaces what an itemizer deducts needs the same comparison, as
            # itemized_taxable_income_deductions is not what it allows.
            itemizing = get_itemization_branch(tax_unit, period, itemizes=True)
            not_itemizing = get_itemization_branch(tax_unit, period, itemizes=False)
            # The deductions compared are everything each choice takes from
            # gross income: every deduction from adjusted gross income on
            # that side (with the qualified business income deduction and,
            # for an itemizer, wagering losses), and, for not itemizing, the
            # lower adjusted gross income (line 10b and what follows from it,
            # such as taxable Social Security).
            agi_reduction = itemizing.calculate(
                "adjusted_gross_income", period
            ) - not_itemizing.calculate("adjusted_gross_income", period)
            itemized_deductions = itemizing.calculate(
                "taxable_income_deductions_if_itemizing", period
            )
            standard_deduction = (
                not_itemizing.calculate(
                    "taxable_income_deductions_if_not_itemizing", period
                )
                + agi_reduction
            )
            if choice_is_replaced:
                # Equal totals stored in 32 bits can differ by a few steps, as
                # for the taxes below, so a difference has to be over a cent
                # and over four steps to count.
                larger_deduction = max_(
                    np.abs(itemized_deductions), np.abs(standard_deduction)
                )
                steps = 4 * np.spacing(larger_deduction.astype(np.float32))
                tolerance = max_(0.01, steps)
                # A filer with nothing that only an itemizer deducts has
                # nothing to elect. A list can keep an expired deduction worth
                # zero, such as car loan interest from 2029. Take what both
                # lists share off the total, rather than adding up the rest, so
                # that a total entered directly counts.
                shared_deductions = sum(
                    itemizing.calculate(deduction, period, map_to="tax_unit")
                    for deduction in p.deductions.deductions_if_itemizing
                    if deduction not in itemizer_only
                )
                may_itemize = itemized_deductions - shared_deductions > tolerance
                # Itemizing also has to deduct more by over the tolerance.
                standard_deduction = standard_deduction.astype(np.float64) + tolerance
        elif limitation.applies and limitation.obbb.applies:
            standard_deduction = add(
                tax_unit,
                period,
                ["standard_deduction", "charitable_deduction_for_non_itemizers"],
            )
            # The itemized deductions the unit would claim if it itemized.
            # The P.L. 119-21 section 68 limitation nets them of the
            # qualified business income deduction, which depends on the
            # itemization choice, so they come from the branch that itemizes
            # (the one that also gives tax_liability_if_itemizing).
            # Calculated before branching, so the branch inherits it when no
            # one repays claim of right income above $3,000.
            tax_unit("total_itemized_taxable_income_deductions", period)
            itemized_deductions = get_itemization_branch(
                tax_unit, period, itemizes=True
            ).calculate("itemized_taxable_income_deductions", period)
        else:
            standard_deduction = add(
                tax_unit,
                period,
                ["standard_deduction", "charitable_deduction_for_non_itemizers"],
            )
            itemized_deductions = tax_unit("itemized_taxable_income_deductions", period)
        if parameters(period).gov.simulation.branch_to_determine_itemization:
            itemizing_tax = tax_unit("tax_liability_if_itemizing", period)
            standard_tax = tax_unit("tax_liability_if_not_itemizing", period)
            if period.start.year >= 2022:
                # C.R.S. 39-22-104(4)(m)(I) gives the Colorado charitable
                # subtraction only to filers who claim the federal basic
                # standard deduction, so the election changes Colorado tax.
                # Colorado's guidance also bars dependents. The 2021 return
                # barred filers who deducted gifts federally, so start in 2022.
                colorado = (
                    (tax_unit.household("state_code", period) == StateCode.CO)
                    & (tax_unit("basic_standard_deduction", period) > 0)
                    & ~tax_unit("head_or_spouse_is_dependent_elsewhere", period)
                )
                if colorado.any():
                    co_itemizing_tax = get_itemization_branch(
                        tax_unit, period, itemizes=True
                    ).calculate("co_income_tax", period)
                    co_standard_tax = get_itemization_branch(
                        tax_unit, period, itemizes=False
                    ).calculate("co_income_tax", period)
                    itemizing_tax = itemizing_tax + where(colorado, co_itemizing_tax, 0)
                    standard_tax = standard_tax + where(colorado, co_standard_tax, 0)
            # Form 502 instructions, FAQ 3: "You may claim itemized deductions
            # on your Maryland return only if you claimed itemized deductions
            # on your federal return." Modeled county rates start in 2021.
            maryland = tax_unit.household("state_code", period) == StateCode.MD
            if period.start.year >= 2021 and maryland.any():

                def maryland_tax(itemizes):
                    branch = get_itemization_branch(tax_unit, period, itemizes)
                    # As in local_tax, subtract Montgomery County's refundable
                    # match, which depends on the state tax before credits.
                    return (
                        branch.calculate("md_income_tax", period)
                        + branch.calculate(
                            "md_local_income_tax_before_refundable_credits", period
                        )
                        - branch.calculate("md_montgomery_eitc", period)
                    )

                itemizing_tax = itemizing_tax + where(maryland, maryland_tax(True), 0)
                standard_tax = standard_tax + where(maryland, maryland_tax(False), 0)
            # Two taxes that should be equal can differ by a few rounding steps.
            # Taxes are stored in 32 bits, where one step is more than a cent
            # from $131,072 up, so the tolerance grows with the tax. Four steps
            # pass a cent from $32,768.
            CENT = 0.01
            larger_tax = max_(np.abs(itemizing_tax), np.abs(standard_tax))
            rounding = 4 * np.spacing(larger_tax.astype(np.float32))
            tax_is_tied = np.abs(itemizing_tax - standard_tax) <= max_(CENT, rounding)
            # When tax liabilities tie (typical at low/moderate income where
            # refundable credits absorb the tax), fall back to the federal-level
            # deduction comparison. This matches the non-branching path below and
            # the IRS / TaxAct / TAXSIM-comparison default of itemizing whenever
            # itemized deductions exceed the standard deduction.
            return may_itemize & where(
                tax_is_tied,
                itemized_deductions > standard_deduction,
                itemizing_tax < standard_tax,
            )
        # determine federal itemization behavior by comparing deductions
        return may_itemize & (itemized_deductions > standard_deduction)
