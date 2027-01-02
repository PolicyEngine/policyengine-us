from policyengine_us.model_api import *


class tax_unit_income_ami_ratio(Variable):
    value_type = float
    entity = TaxUnit
    label = "Ratio of household income to area median income"
    unit = "/1"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t42/s18795a/#c-4",
        "https://www.law.cornell.edu/uscode/text/42/18795a#d_4",
        # PDF pages 11, 73
        "https://www.energy.gov/sites/default/files/2024-12/program-requirements-and-application-instructions_121624.pdf.pdf#page=11",
        "https://www.energy.gov/sites/default/files/2024-12/program-requirements-and-application-instructions_121624.pdf.pdf#page=12",
        "https://www.huduser.gov/portal/datasets/il/il25/IncomeLimitsMethodology-FY25.pdf#page=6",
    )

    def formula(tax_unit, period, parameters):
        # Annual income is the adjusted gross income of all tax units in the
        # home, using the Form 1040 measure DOE lists. HUD's AMI is for a
        # four-person family; HUD's family-size factors (70% for one person
        # through 100% for four, plus 8% per person above four) scale it to
        # the household's size.
        p = parameters(period).gov.hud.ami_limit
        # DOE counts "the occupant(s) living in a dwelling unit", so every tax unit
        # in the home counts, once each.
        first = tax_unit.members_position == 0
        agi = tax_unit("adjusted_gross_income", period)
        income = tax_unit.household.sum(tax_unit.project(agi) * first).astype(agi.dtype)
        ami = tax_unit.household("ami", period)
        # Count the people in the home, because a return can include somebody
        # who lives elsewhere.
        size = tax_unit.household.nb_persons()
        # HUD's table starts at one person. A home without members uses that row.
        size_capped_at_4 = clip(size, 1, 4)
        size_exceeding_4 = max_(size - 4, 0)
        size_factor = (
            p.family_size.MODERATE[size_capped_at_4]
            + p.per_person_exceeding_4.MODERATE * size_exceeding_4
        )
        size_adjusted_ami = ami * size_factor
        # HUD reports no AMI for a missing or unknown county. Return zero
        # there, the value this variable took before it had a formula.
        return np.divide(
            income,
            size_adjusted_ami,
            out=np.zeros_like(income),
            where=size_adjusted_ami > 0,
        )
