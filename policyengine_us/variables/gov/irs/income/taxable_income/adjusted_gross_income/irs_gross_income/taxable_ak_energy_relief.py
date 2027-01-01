from policyengine_us.model_api import *


class taxable_ak_energy_relief(Variable):
    value_type = float
    entity = Person
    label = "Alaska energy relief payment in gross income"
    unit = USD
    documentation = (
        "The part of ak_energy_relief in federal gross income. It is zero "
        "before the modeled energy relief program began in 2022, and holds none "
        "of a payment from the 2022 program, which the IRS lets recipients "
        "exclude whether they got it in 2022 or in 2023. It holds all of each "
        "payment from 2024 on, which Alaska pays as part of the taxable "
        "dividend. Like a regular dividend, a payment that a dataset or user "
        "supplies counts wherever the recipient lives. See "
        "docs/validation/alaska-pfd.md. If a reform lists ak_energy_relief "
        "directly, this component contributes zero to avoid counting it twice."
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partI-sec61.htm",
        "https://www.irs.gov/newsroom/irs-issues-guidance-on-state-tax-payments-to-help-taxpayers",
        # PDF pages 2 and 13-14 (sections 2 and 4.03).
        "https://www.irs.gov/pub/irs-drop/n-23-56.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/p525--2023.pdf#page=37",
        "https://www.irs.gov/pub/irs-prior/p525--2024.pdf#page=32",
        "https://pfd.alaska.gov/payments/tax-information",
    )

    def formula_2022(person, period, parameters):
        # Before the modeled 2022 program, the variable defaults to zero.
        # Earlier gross income calculations need not read the relief parameters.
        # No defined_for: ak_energy_relief computes nothing for people who live
        # outside Alaska, and when a dataset or user supplies a payment for
        # someone who has since moved, the payment stays in gross income.
        p = parameters(period).gov.irs.gross_income
        if "ak_energy_relief" in p.sources:
            return 0
        return where(
            p.ak_energy_relief_excluded,
            0,
            person("ak_energy_relief", period),
        )
