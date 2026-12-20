from policyengine_us.model_api import *


class ny_tax_unit_is_required_to_file(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Required to file a New York resident income tax return"
    documentation = (
        "Models the federal filing obligation (IRC section 6012 gross-income "
        "thresholds, section 6017 self-employment net earnings of $400 or "
        "more, unreported payroll tax on Forms 4137/8919, and advance premium "
        "tax credit payments under 26 CFR 1.6011-8(a)) and the New York "
        "recomputed federal AGI plus New York additions test. Supply the "
        "filing obligation if another provision applies, such as a lump-sum "
        "distribution subject to tax under section 603."
    )
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/651",  # (a)(1)
        "https://www.law.cornell.edu/uscode/text/26/6017",
        "https://www.ecfr.gov/current/title-26/section-1.6011-8",
        "https://www.tax.ny.gov/pdf/2020/inc/it201i_2020.pdf#page=6",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # IRC section 6017 requires a federal return for net earnings from
        # self-employment of $400 or more (taxable_self_employment_income is
        # zero below the $400 exemption and positive at or above $400).
        se_required = tax_unit.any(
            head_or_spouse & (person("taxable_self_employment_income", period) > 0)
        )
        # Form 1040 Chart C: unreported Social Security or Medicare tax
        # (Forms 4137 and 8919) also triggers a federal filing obligation.
        unreported_payroll_required = tax_unit("unreported_payroll_tax", period) > 0
        # 26 CFR 1.6011-8(a): any tax unit member receiving advance PTC
        # payments triggers a federal filing obligation (Form 8962).
        aptc_required = tax_unit.any(
            person("aca_advance_ptc_paid_on_eligible_estimate", period)
        )
        # Form IT-201 instructions use New York recomputed federal AGI
        # (including 2020 Form IT-558 decoupling adjustments) plus NY additions.
        income = add(tax_unit, period, ["ny_recomputed_federal_agi", "ny_additions"])
        threshold = min_(
            parameters(period).gov.states.ny.tax.income.filing_income_threshold,
            tax_unit("ny_standard_deduction", period),
        )
        return (
            tax_unit("tax_unit_is_required_to_file", period)
            | se_required
            | unreported_payroll_required
            | aptc_required
            | (income > threshold)
        )
