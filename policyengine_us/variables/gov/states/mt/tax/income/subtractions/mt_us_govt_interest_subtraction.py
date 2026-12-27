from policyengine_us.model_api import *


class mt_us_govt_interest_subtraction(Variable):
    value_type = float
    entity = Person
    label = "Montana subtraction for US government interest and attributable dividends"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        # MCA 15-30-2120(3)(b)(i), 2024 Form 2 Schedule I, Part I, line 11.
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2024_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=25",
    )

    def formula_2024(person, period, parameters):
        on_return = person("is_tax_unit_head_or_spouse", period) & ~person(
            "is_tax_unit_dependent", period
        )
        classified_interest = max_(0, person("us_govt_interest_person", period))
        tax_unit = person.tax_unit
        # Calculate AGI first so a branch override invalidates this subtraction.
        agi = tax_unit("adjusted_gross_income", period)
        supplied_agi = has_input_for_period(
            person.simulation, "adjusted_gross_income", period
        )
        interest = person("taxable_interest_income", period)
        dividends = person("dividend_income", period)
        # Core fills omitted entries with zeros. With supplied AGI, two zeros
        # mean unknown components for this person, even if explicitly supplied.
        unknown_components = supplied_agi & (interest == 0) & (dividends == 0)
        # Match the positive amounts included by irs_gross_income.
        cap = max_(0, interest) + max_(0, dividends)
        if supplied_agi:
            # Dividends don't tell us whether zero taxable interest was entered
            # or omitted. Supplied AGI shows how much more could be included.
            unexplained = (
                agi
                + tax_unit("above_the_line_deductions", period)
                - tax_unit.sum(person("irs_gross_income", period))
            )
            # Reserve the two-zero filer's full amount before sharing the
            # balance in proportion to each filer's uncovered interest.
            reserved = tax_unit.sum(
                on_return * unknown_components * classified_interest
            )
            available = max_(0, unexplained - reserved)
            needs_interest = on_return & (interest == 0) & (dividends > 0)
            shortfall = needs_interest * max_(0, classified_interest - dividends)
            total_shortfall = tax_unit.sum(shortfall)
            share = np.divide(
                shortfall,
                total_shortfall,
                out=np.zeros_like(total_shortfall),
                where=total_shortfall > 0,
            )
            cap = cap + share * min_(available, total_shortfall)
        classified_interest = on_return * where(
            unknown_components, classified_interest, min_(classified_interest, cap)
        )

        # Federal AGI deducts section 135 exclusions recorded on any member.
        # Apply each exclusion to that person's classified amount first. After
        # a repeal, AGI holds the interest and there is nothing to apply.
        exclusions = above_the_line(parameters, period, ["us_bonds_for_higher_ed"])
        exclusion = max_(0, add(person, period, exclusions))
        remaining_interest = max_(0, classified_interest - exclusion)

        # Spread any unmatched exclusion across the filers in proportion to
        # the classified amounts they have left on this return.
        return_interest = tax_unit.sum(remaining_interest)
        unmatched_exclusion = tax_unit.sum(max_(0, exclusion - classified_interest))
        return_fraction = np.divide(
            max_(0, return_interest - unmatched_exclusion),
            return_interest,
            out=np.zeros_like(return_interest),
            where=return_interest > 0,
        )
        return remaining_interest * return_fraction
