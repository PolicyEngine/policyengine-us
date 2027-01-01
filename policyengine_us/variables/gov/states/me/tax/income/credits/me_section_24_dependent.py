from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number


class me_section_24_dependent(Variable):
    value_type = bool
    entity = Person
    label = "Dependent for whom a Maine filer qualifies for a federal section 24 credit"
    documentation = (
        "Whether the filer qualifies for the federal Child Tax Credit or, from "
        "2018, the credit for other dependents for this dependent. This tests "
        "who qualifies, not the federal dollar amounts, so a reform that sets "
        "those amounts to zero does not remove the dependent from Maine's "
        "credits. From 2018 every dependent with a TIN can count, so a reform "
        "of which Social Security cards a child needs for the Child Tax "
        "Credit does not change who counts here."
    )
    definition_period = YEAR
    defined_for = "is_tax_unit_dependent"
    reference = (
        # "Code": the federal code as of December 31, 2025.
        "https://legislature.maine.gov/statutes/36/title36sec111.html",
        # The Maine credits that count these dependents.
        "https://legislature.maine.gov/statutes/36/title36sec5219-SS.html",
        "https://legislature.maine.gov/statutes/36/title36sec5213-A.html",
        "https://legislature.maine.gov/statutes/36/title36sec5219-KK.html",
        "https://uscode.house.gov/us/usc/t26/s24/#c",
        "https://uscode.house.gov/us/usc/t26/s24/#e",
        "https://uscode.house.gov/us/usc/t26/s24/#h-4",
        "https://uscode.house.gov/us/usc/t26/s152/#b-1",
        # 2025 Form 1040ME Instructions, line 13a.
        "https://www.maine.gov/revenue/sites/maine.gov.revenue/files/inline-files/25_1040me_gen_instr_w_cover_pg.pdf#page=5",
        # 2025 Instructions for Schedule 8812, TIN Required by Due Date of
        # Your Return To Claim the ODC, and Credit for Other Dependents.
        # PDF pages 1-2.
        "https://www.irs.gov/pub/irs-prior/i1040s8--2025.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.tax.income.credits
        # The Child Tax Credit: the child and filer tests of IRC 24(c), (e)
        # and (h)(7).
        qualifying_child = person("ctc_qualifying_child", period)
        # The credit for other dependents (IRC 24(h)(4)) reaches every other
        # dependent, including a child who fails, or whose filer fails, the
        # Child Tax Credit social security number rule.
        qualifies = qualifying_child | p.counts_other_dependents
        # For either credit the dependent needs an SSN, ITIN or ATIN (IRC
        # 24(e)(1)). ctc_qualifying_child reads ssn_card_type, which defaults
        # to a citizen's card, so test has_tin here as well.
        dependent_has_tin = has_taxpayer_number(person, period)
        # For either credit the filer, and on a joint return each spouse, needs
        # an SSN or ITIN (IRC 24(e)(2)). ctc_qualifying_child applies that test
        # already, but a federal reform can drop it.
        filer_has_tin = person.tax_unit(
            "filer_meets_ctc_identification_requirements", period
        )
        # A return on which a filer can be claimed as a dependent has no
        # dependents (IRC 152(b)(1)).
        filer_is_dependent = person.tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        return qualifies & dependent_has_tin & filer_has_tin & ~filer_is_dependent
