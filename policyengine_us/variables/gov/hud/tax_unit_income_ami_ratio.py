from policyengine_us.model_api import *


class tax_unit_income_ami_ratio(Variable):
    value_type = float
    entity = TaxUnit
    label = "Ratio of tax unit income to area median income"
    unit = "/1"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/18795a#c_4",
        "https://www.energy.gov/sites/default/files/2024-12/program-requirements-and-application-instructions_121624.pdf.pdf#page=11",
        "https://www.energy.gov/sites/default/files/2024-12/program-requirements-and-application-instructions_121624.pdf.pdf#page=73",
        "https://www.huduser.gov/portal/datasets/il/il25/IncomeLimitsMethodology-FY25.pdf#page=6",
    )

    def formula(tax_unit, period, parameters):
        # Annual income is adjusted gross income, the Form 1040 measure DOE
        # lists for documenting household income. HUD's AMI is for a
        # four-person family; HUD's family-size factors (70% for one person
        # through 100% for four, plus 8% per person above four) scale it to
        # the tax unit's size.
        p = parameters(period).gov.hud.ami_limit
        income = tax_unit("adjusted_gross_income", period)
        ami = tax_unit.household("ami", period)
        size = tax_unit("tax_unit_size", period)
        size_capped_at_4 = min_(size, 4)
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
