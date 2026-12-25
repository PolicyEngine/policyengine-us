from policyengine_us.model_api import *


class tax_unit_is_required_to_file(Variable):
    value_type = bool
    entity = TaxUnit
    label = "required to file federal taxes"
    documentation = """
    Whether this tax unit is legally required to file a federal income tax
    return, under IRC § 6012 (gross income) or IRC § 6017 (net earnings from
    self-employment).

    Section 6017 requires a return from an individual with net earnings from
    self-employment of $400 or more, however low their gross income. The head
    and the spouse are each tested on their own net earnings. A dependent's
    net earnings call for the dependent's own return, not this one.

    Not modeled: section 6017's exclusion of nonresident aliens and the $100
    floor for church employee income (section 1402(j)(2)(B)), which need
    inputs PE-US doesn't have, and the other reasons to file in Chart C of the
    Form 1040 instructions, such as household employment taxes.
    """
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/6012",
        "https://www.law.cornell.edu/uscode/text/26/6017",
        # Paragraph (a)(1): a return is required "even though he may not be
        # required to make a return under section 6012". Paragraph (b)(1):
        # each spouse's net earnings are tested separately.
        "https://www.law.cornell.edu/cfr/text/26/1.6017-1",
        # Chart C, item 3: "You had net earnings from self-employment of at
        # least $400."
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=11",
    )

    def formula(tax_unit, period, parameters):
        required_under_section_6012 = tax_unit(
            "tax_unit_is_required_to_file_under_section_6012", period
        )
        # Section 6017 and Treas. Reg. 1.6017-1(a)(1): an individual with
        # "self-employment income, as defined in section 1402(b)" must make a
        # return even when section 6012 asks for none. That is net earnings of
        # $400 or more. taxable_self_employment_income is the net earnings,
        # after the section 1402(a)(12) deduction, or zero when they are less
        # than $400. The Social Security wage base does not limit it, so a
        # worker with wages above the base still has to file. Each spouse is
        # tested on their own net earnings (Treas. Reg. 1.6017-1(b)(1)).
        person = tax_unit.members
        has_self_employment_income = tax_unit.any(
            person("is_tax_unit_head_or_spouse", period)
            & (person("taxable_self_employment_income", period) > 0)
        )
        return required_under_section_6012 | has_self_employment_income
