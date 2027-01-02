from policyengine_us.model_api import *


class ok_military_retirement_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma military retirement exclusion"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Despite the subtractions folder, this feeds Oklahoma's adjustments to "
        "Oklahoma adjusted gross income (ok_adjustments), not its subtractions "
        "from federal adjusted gross income."
    )
    reference = (
        # OAC 710:50-15-49(g)
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/resources/rules-and-policies/agency-rules/2026/Chapter50-Income-2026.pdf#page=53",
        # 68 O.S. 2358(E)(17)
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=553297",
        # 2025 Form 511 instructions, Chart B (filing requirements for dependents)
        # and Schedule 511-A line 4
        # PDF pages 5, 17
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/511-Pkt-2025.pdf#page=5",
        # 2026 Form 511 instructions, Chart B and Schedule 511-A line 4
        # PDF pages 5, 15
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=5",
        # 2021 Form 511 instructions, Schedule 511-A line 4
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2021/511-Pkt-2021.pdf#page=17",
        "https://uscode.house.gov/us/usc/t10/s1201/",
    )
    defined_for = StateCode.OK

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.ok.tax.income.agi.subtractions.military_retirement
        person = tax_unit.members
        retired_pay, disability_pay = military_pay(person, period, parameters)
        taxable_disability_pay = person(
            "taxable_disability_benefits_from_armed_forces", period
        )
        # The percentage is taken of the benefits received. The exclusion stops
        # at the amount in federal adjusted gross income.
        adjust_military_retirement_amount = (retired_pay + disability_pay) * p.rate
        capped_exclusion_amount = max_(p.floor, adjust_military_retirement_amount)
        military_retirement_benefits = retired_pay + taxable_disability_pay
        # Dependents' income is not in federal AGI; they report it on their
        # own return. A filer under 18 can claim the parent living with them.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period) & ~person(
            "is_tax_unit_dependent", period
        )
        return tax_unit.sum(
            min_(military_retirement_benefits, capped_exclusion_amount) * head_or_spouse
        )


def military_pay(person, period, parameters):
    retired_pay = person("military_retirement_income", period)
    if period.start.year >= 2010:
        sources = parameters(period).gov.irs.gross_income.sources
        if "military_retirement_income" not in sources:
            retired_pay = 0
        if "taxable_disability_benefits" not in sources:
            return retired_pay, 0

    # Armed forces disability retirement is retired pay (10 U.S.C. 1201).
    military = person("disability_benefits_from_military_plan", period)
    disability_pay = min_(military, person("disability_benefits", period))
    if period.start.year < 2010:
        # Before the federal source list starts, exclude fully exempt pay.
        # For partial exemptions keep the existing gross base because the
        # percentage could apply to all benefits or only to taxable benefits.
        exempt = person("tax_exempt_disability_benefits", period)
        disability_pay = where(exempt >= military, 0, disability_pay)
    armed_forces = person("military_retirement_pay_is_armed_forces", period)
    return retired_pay, armed_forces * disability_pay
