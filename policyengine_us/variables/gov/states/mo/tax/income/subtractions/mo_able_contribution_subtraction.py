from policyengine_us.model_api import *


class mo_able_contribution_subtraction(Variable):
    value_type = float
    entity = Person
    label = "Missouri ABLE contribution subtraction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Form MO-A, Part 1, Line 15: contributions to the Missouri ABLE "
        "program, subtracted from federal adjusted gross income up to a cap "
        "for the return. The able_contributions_person input does not record "
        "the program, so the model assumes every contribution went to a "
        "Missouri ABLE account. Only the head's and spouse's contributions "
        "count, and the return's subtraction is split between them in "
        "proportion to their contributions."
    )
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=209.625",
        # PDF page 15, Form MO-A Line 15.
        "https://dor.mo.gov/forms/MO-1040%20Instructions_2026.pdf#page=15",
    )
    defined_for = StateCode.MO

    def formula_2015(person, period, parameters):
        p = parameters(period).gov.states.mo.tax.income.subtractions.able_contributions
        tax_unit = person.tax_unit
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        contributions = (
            max_(0, person("able_contributions_person", period)) * head_or_spouse
        )
        total = tax_unit.sum(contributions)
        unit_subtraction = min_(total, p.cap[tax_unit("filing_status", period)])
        share = np.zeros_like(total)
        mask = total > 0
        share[mask] = contributions[mask] / total[mask]
        return share * unit_subtraction
