from policyengine_core.data_storage.store_history import next_sequence_number

from policyengine_us.model_api import *


def _has_supplied_input(simulation, period, name):
    holder = simulation.get_holder(name)
    # Record the presence check so Core can invalidate a cached subtraction.
    holder._record_store(period, next_sequence_number())
    return period in holder.get_input_periods(simulation.branch_name)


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
        simulation = person.simulation
        supplied_agi = _has_supplied_input(simulation, period, "adjusted_gross_income")
        # Use the classified amount when supplied AGI lacks interest or dividend inputs.
        if not supplied_agi or (
            _has_supplied_input(simulation, period, "taxable_interest_income")
            and _has_supplied_input(simulation, period, "dividend_income")
        ):
            # Match the interest and dividend sources included by irs_gross_income.
            interest = max_(0, person("taxable_interest_income", period))
            dividends = max_(0, person("dividend_income", period))
            classified_interest = min_(classified_interest, interest + dividends)
        classified_interest = on_return * classified_interest

        # Federal AGI deducts section 135 exclusions recorded on any member.
        # Apply each exclusion to that person's classified amount first.
        exclusion = max_(0, person("us_bonds_for_higher_ed", period))
        remaining_interest = max_(0, classified_interest - exclusion)

        # Spread any unmatched exclusion across the filers in proportion to
        # the classified amounts they have left on this return.
        tax_unit = person.tax_unit
        return_interest = tax_unit.sum(remaining_interest)
        unmatched_exclusion = tax_unit.sum(max_(0, exclusion - classified_interest))
        return_fraction = np.divide(
            max_(0, return_interest - unmatched_exclusion),
            return_interest,
            out=np.zeros_like(return_interest),
            where=return_interest > 0,
        )
        return remaining_interest * return_fraction
