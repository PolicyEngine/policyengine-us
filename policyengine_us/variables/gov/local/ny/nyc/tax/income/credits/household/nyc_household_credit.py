from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.tax.income.credits.ny_household_credit_potential import (
    linked_separate_spouse_household_inputs,
)


class nyc_household_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "NYC Household Credit"
    unit = USD
    definition_period = YEAR
    defined_for = "in_nyc"
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/1310",
        "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=13",
    )

    def formula(tax_unit, period, parameters):
        # Recomputed federal AGI (IT-201 line 19a), which differs from
        # federal AGI in 2020 by the charitable deduction for non-itemizers.
        federal_agi = tax_unit("ny_recomputed_federal_agi", period)

        # Then get their filing status.
        filing_status = tax_unit("filing_status", period)

        # Then get the household credit part of the parameter tree.
        p = parameters(period).gov.local.ny.nyc.tax.income.credits.household

        filing_statuses = filing_status.possible_values

        # Tax Law 1310(d) counts the exemptions each household is entitled to
        # and excludes, among unmarried individuals, one whom another taxpayer
        # can claim; a husband and wife, a head of household and a surviving
        # spouse are households in their own right. At line 48 the IT-201
        # instructions say "If you marked the Yes box at item C ... you do not
        # qualify for this credit" for every return; the model follows the
        # statute.
        dependent_filer = tax_unit("head_or_spouse_is_dependent_elsewhere", period)
        single = filing_status == filing_statuses.SINGLE
        separate = filing_status == filing_statuses.SEPARATE
        exemptions = tax_unit("exemptions_count", period)
        # A husband and wife filing separately are one household: 1310(d)
        # aggregates "their federal adjusted gross incomes ... irrespective
        # of whether joint or separate city income tax returns are filed",
        # and each spouse gets "one-half the credit otherwise allowed his or
        # her household" (IT-201 Table 6: AGI and dependents "from both
        # returns", plus one for each spouse). When both separate spouses are
        # modeled in the same marital unit, use the linked spouse's actual AGI
        # and exemptions unless explicitly overridden.
        spouse_agi, spouse_exemptions = linked_separate_spouse_household_inputs(
            tax_unit, period, separate, federal_agi, exemptions
        )
        separate_agi = federal_agi + spouse_agi
        separate_exemptions = exemptions + spouse_exemptions
        amount = select(
            [
                filing_status == filing_statuses.SINGLE,
                filing_status == filing_statuses.SEPARATE,
            ],
            [
                # Single filers get a flat amount.
                p.flat_amount.calc(federal_agi, right=True),
                # Tax Law 1310(d)(3)(C) gives a separate filer "one-half the
                # credit otherwise allowed his or her household": the married
                # amount per exemption at the couple's AGI, times the couple's
                # exemptions, halved. The IT-201 instructions say under Table 6
                # that "The credit amounts have been rounded", and the table's
                # half amounts can differ by a dollar or more; the model
                # follows the statute.
                p.other_per_dependent.calc(separate_agi, right=True)
                * separate_exemptions
                / 2,
            ],
            # Joint, head of household, and surviving spouse filers have a different
            # amount per exemption, varying with AGI.
            default=p.other_per_dependent.calc(federal_agi, right=True) * exemptions,
        )
        return where(dependent_filer & single, 0, amount)
