from policyengine_us.model_api import *


class in_disability_retirement_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana disability retirement deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Schedule 2 code 602 (Schedule IT-2440), for people who retired on "
        "disability and were permanently and totally disabled when they "
        "retired. There is no age limit. Disability pay is limited to $100 "
        "for each week it was received; weekly pay is assumed level over "
        "permanent_disability_retirement_pay_weeks, as Table A of IT-2440 "
        "averages it. Following IC 6-3-2-9, each spouse's deduction is "
        "reduced by the federal AGI excess; Schedule IT-2440 subtracts it "
        "once per return (candidate "
        "us-in:disability-retirement-agi-excess-per-spouse)."
    )
    reference = (
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-2-9",
        # PDF pages 1-2
        "https://www.in.gov/dor/files/reference/ib70.pdf#page=1",
        # 2026 IT-40 booklet, deduction 602
        "https://forms.in.gov/Download.aspx?id=17336#page=20",
        # 2026 Schedule IT-2440
        "https://forms.in.gov/Download.aspx?id=17334#page=1",
        "https://www.in.gov/dor/files/reference/ib70.pdf#page=2",
    )
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        p = (
            parameters(period)
            .gov.states["in"]
            .tax.income.deductions.disability_retirement
        )
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        disability_pay = person("permanent_disability_retirement_pay", period)
        # STEPS ONE-TWO: the individual's disability pay, at most $100 for
        # each week it was received.
        weeks = clip(
            person("permanent_disability_retirement_pay_weeks", period),
            0,
            WEEKS_IN_YEAR,
        )
        capped_pay = min_(disability_pay, p.weekly_cap * weeks)
        # STEPS THREE-FOUR: less federal AGI above $15,000 ($7,500 married
        # filing separately), for each individual.
        filing_status = tax_unit("filing_status", period)
        agi = tax_unit("adjusted_gross_income", period)
        reduction = max_(0, agi - p.reduction_threshold[filing_status])
        deduction = max_(0, capped_pay - person.tax_unit.project(reduction))
        return tax_unit.sum(head_or_spouse * deduction)
