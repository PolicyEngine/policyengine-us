from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.retirement_savings.savers_credit_employer_pension_distributions import (
    beside_dependent,
)


class savers_credit_person(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Retirement Savings Credit for eahc individual person"
    unit = USD
    reference = (
        "https://www.irs.gov/pub/irs-pdf/f8880.pdf",
        "https://uscode.house.gov/us/usc/t26/s25B/#b",
        "https://uscode.house.gov/us/usc/t26/s25B/#c",
        "https://uscode.house.gov/us/usc/t26/s25B/#d-2",
    )
    defined_for = "savers_credit_eligible_person"

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.credits.retirement_saving

        qualified_contributions = person(
            "savers_credit_qualified_contributions", period
        )
        capped_qualified_contributions = min_(
            qualified_contributions, p.contributions_cap
        )

        # 26 U.S.C. 25B(e): adjusted gross income is determined without
        # regard to sections 911, 931 and 933.
        agi = person.tax_unit("agi_plus_section_911_931_933_exclusions", period)

        # AGI threshold for the rate
        filing_status = person.tax_unit("filing_status", period)
        # Joint as the base
        scale = p.rate.threshold_adjustment
        threshold_adjustment = scale[filing_status]
        unmarried = beside_dependent(person, period, parameters)
        if unmarried.any():
            # The other adult isn't a spouse. Take the saver's own income, and
            # the scale of a head of household if a relative is on the return.
            income = person("adjusted_gross_income_person", period)
            agi = agi - where(unmarried, person.tax_unit.sum(income) - income, 0)
            related = person("is_related_to_head_or_spouse", period)
            own_scale = where(
                person.tax_unit.sum(related) > related,
                scale.HEAD_OF_HOUSEHOLD,
                scale.SINGLE,
            )
            threshold_adjustment = where(unmarried, own_scale, threshold_adjustment)
        # Section 25B(b) applies each rate through its inclusive AGI ceiling.
        # Use the published band tops without rounding AGI or shifting a top
        # to the next dollar, which would retain the higher rate for cents.
        adjusted_agi = agi / threshold_adjustment
        credit_rate = p.rate.joint.calc(adjusted_agi, right=True)
        return credit_rate * capped_qualified_contributions
