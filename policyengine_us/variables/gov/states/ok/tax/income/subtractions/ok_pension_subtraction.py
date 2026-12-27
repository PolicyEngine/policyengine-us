from policyengine_us.model_api import *


class ok_pension_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma pension subtraction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Despite the subtractions folder, this feeds Oklahoma's adjustments to "
        "Oklahoma adjusted gross income (ok_adjustments), not its subtractions "
        "from federal adjusted gross income. A lump-sum distribution taxed on "
        "federal Form 4972, which Oklahoma adds back to income, counts toward "
        "the head's limit."
    )
    reference = (
        # 68 O.S. 2358(E)(8) and (E)(13)
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=553297",
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2024/511-Pkt-2024.pdf#page=17",
        # 2025 Form 511 instructions, Chart B (filing requirements for dependents)
        # and Schedule 511-A lines 5 and 6
        # PDF pages 5, 17
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/511-Pkt-2025.pdf#page=5",
        # 2026 Form 511 instructions, Chart B, Schedule 511-A lines 5 and 6
        # and the Schedule 511-B line B3 note on lump-sum distributions
        # PDF pages 5, 15-16, 19
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=5",
    )
    defined_for = StateCode.OK

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ok.tax.income.agi.subtractions
        person = tax_unit.members
        # Get pension and retirement income for each person in the tax unit
        pensions = add(person, period, p.pension_sources)
        # Schedule 511-A line A5 leaves out the civil service retirement
        # benefits already excluded on line A3.
        csrs_excluded = person("ok_civil_service_retirement_exclusion_person", period)
        pensions = max_(0, pensions - csrs_excluded)
        # 68 O.S. 2358(E)(13)(c)(6) counts "lump-sum distributions from a
        # retirement plan which satisfies the requirements of Section 402(e)"
        # among retirement benefits, and the Schedule 511-B line B3 note says
        # the lump sum added back to income "may qualify". The return reports
        # one Form 4972 amount, so it counts toward the head's limit.
        lump_sum = person.tax_unit("form_4972_lumpsum_distributions", period)
        head = person("is_tax_unit_head", period)
        pensions = pensions + max_(0, lump_sum) * head
        # Each person can subtract up to the pension limit, but not more than
        # the amount included in federal AGI. Dependents' income is not in
        # federal AGI; they report it on their own return.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        return tax_unit.sum(min_(p.pension_limit, pensions) * head_or_spouse)
