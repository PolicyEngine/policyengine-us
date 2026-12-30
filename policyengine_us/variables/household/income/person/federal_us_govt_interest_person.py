from policyengine_us.model_api import *


class federal_us_govt_interest_person(Variable):
    value_type = float
    entity = Person
    label = "U.S. government interest included in federal AGI by filer"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.lis.virginia.gov/vacode/title58.1/chapter3/section58.1-322.02/"
    )

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        filer = person("is_tax_unit_head_or_spouse", period) & ~person(
            "is_tax_unit_dependent", period
        )
        reported = max_(0, person("us_govt_interest_person", period)) * filer
        interest = person("taxable_interest_income", period)
        agi = tax_unit("adjusted_gross_income", period)
        # Core records input presence for the array and fills omitted returns
        # with zero. Only a return with its own nonzero AGI can establish
        # inclusion when the interest component is missing.
        supplied = has_input_for_period(
            person.simulation, "adjusted_gross_income", period
        )
        unknown = supplied & (agi != 0) & (interest == 0)
        included = where(unknown, reported, min_(reported, max_(0, interest)))

        # Apply the active federal deduction to its owner first. An amount
        # recorded on a dependent also reduces the filers' federal AGI.
        deductions = above_the_line(parameters, period, ["us_bonds_for_higher_ed"])
        excluded = max_(0, add(person, period, deductions))
        remaining = max_(0, included - excluded)
        unmatched = tax_unit.sum(max_(0, excluded - included))
        total = tax_unit.sum(remaining)
        return remaining * np.divide(
            max_(0, total - unmatched),
            total,
            out=np.zeros_like(total),
            where=total > 0,
        )
