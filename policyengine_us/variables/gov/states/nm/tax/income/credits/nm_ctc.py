from policyengine_us.model_api import *


class nm_ctc(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico child income tax credit"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://nmonesource.com/nmos/nmsa/en/item/4340/index.do#!fragment/zoupio-_Toc140503818/BQCwhgziBcwMYgK4DsDWszIQewE4BUBTADwBdoAvbRABwEtsBaAfX2zgEYAWABgFYeAZgAcHYQEoANMmylCEAIqJCuAJ7QA5BskRCYXAiUr1WnXoMgAynlIAhdQCUAogBknANQCCAOQDCTyVIwACNoUnZxcSA",
        "https://realfile.tax.newmexico.gov/2025pit-rc-ins.pdf#page=10",
    )
    defined_for = StateCode.NM
    end = "2031-12-31"  # NMSA 7-2-18.34(A)

    # Laws 2022, Chapter 47, Section 5(A): tax years beginning January 1, 2023.
    # https://www.nmlegis.gov/Sessions/22%20Regular/final/HB0163.pdf#page=14
    # Laws 2023, Chapter 211, Section 43(A) retains Section 9's 2023 onset.
    # https://www.nmlegis.gov/Sessions/23%20Regular/final/HB0547.pdf#page=118
    def formula_2023_01_01(tax_unit, period, parameters):
        # Legal code refers to "adjusted gross income",
        # Tax form does not specify if federal or state AGI
        agi = tax_unit("adjusted_gross_income", period)
        # NMSA 7-2-18.34(J)(2) defines qualifying children by IRC 152(c),
        # without the Social Security number requirement of the federal EITC.
        children = tax_unit("nm_ctc_qualifying_children", period)
        p = parameters(period).gov.states.nm.tax.income.credits.ctc
        amount_per_child = p.amount.calc(agi, right=True)
        amount = amount_per_child * children
        # Halve the credit if married filing separately.
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        denominator = where(separate, 2, 1)
        # NMSA 7-2-18.34(A) allows the credit to "a taxpayer who is a resident
        # and is not a dependent of another individual". On a joint return a
        # spouse who is not a dependent may still claim it (PIT-RC: "your
        # spouse may still qualify to claim rebates or credits").
        every_filer_dependent = tax_unit("every_filer_is_dependent_elsewhere", period)
        return where(every_filer_dependent, 0, amount / denominator)
