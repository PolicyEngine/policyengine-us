from policyengine_us.tools.general import has_input_for_period
from policyengine_us.model_api import *


class ny_household_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "NY household credit"
    unit = USD
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # (b)
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ny.tax.income.credits.household_credit
        filing_status = tax_unit("filing_status", period)
        filing_statuses = filing_status.possible_values
        # Include spouse's AGI if filing separately (Tax Law section 606(b)(3)(C)).
        # When both separate spouses are modeled in the same marital unit and
        # spouse_separate_adjusted_gross_income is not explicitly supplied, use
        # the linked spouse's actual NY recomputed federal AGI instead of
        # duplicating the filer's own AGI.
        own_agi = tax_unit("ny_recomputed_federal_agi", period)
        spouse_agi = tax_unit("spouse_separate_adjusted_gross_income", period)
        separate = filing_status == filing_statuses.SEPARATE
        if separate.any() and not has_input_for_period(
            tax_unit.simulation, "spouse_separate_adjusted_gross_income", period
        ):
            person = tax_unit.members
            marital_unit = person.marital_unit
            sep_head = person("is_tax_unit_head", period) & tax_unit.project(separate)
            linked_sep_head = sep_head & (marital_unit.sum(sep_head) == 2)
            if linked_sep_head.any():
                head_agi = where(linked_sep_head, tax_unit.project(own_agi), 0)
                linked_spouse_agi = tax_unit.sum(
                    where(
                        linked_sep_head,
                        marital_unit.sum(head_agi) - head_agi,
                        0,
                    )
                )
                spouse_agi = where(
                    tax_unit.any(linked_sep_head), linked_spouse_agi, spouse_agi
                )
        agi = own_agi + spouse_agi
        # Single filers: based only on AGI.
        single = filing_status == filing_statuses.SINGLE
        # Use `right=True` to reflect "over...but not over".
        amount_if_single = p.single.calc(agi, right=True)
        single_amount = single * amount_if_single
        # All others are based on AGI and the number of exemptions. Tax Law
        # 606(b)(2)(B) and (3)(B) count "the number of exemptions for which
        # the taxpayer (or in the case of a husband and wife, taxpayers) is
        # entitled to a deduction" for federal purposes, which leaves out a
        # filer whom another taxpayer can claim (exemptions_count). A married
        # couple filing separately uses the couple's combined AGI and
        # exemptions; the model has no record of the other spouse's
        # claimability, so the spouse's separate unit counts at its size.
        size = tax_unit("exemptions_count", period) + tax_unit(
            "spouse_separate_tax_unit_size", period
        )
        non_single_base = p.non_single.base.calc(agi, right=True)
        non_single_additional = p.non_single.additional.calc(agi, right=True)
        # The statute adds the additional amount for each exemption beyond one.
        # With no exemptions (both spouses of a refund-only joint return can
        # be claimed) that is one less than none, so the base is reduced;
        # the credit is not negative.
        total_amount_if_not_single = max_(
            non_single_base + non_single_additional * (size - 1), 0
        )
        # Tax Law 606(b)(3)(C) permits a husband or wife filing a separate
        # return "one-half the credit otherwise allowed his or her household".
        # The IT-201 instructions say under Table 3 that "The credit amounts
        # have been rounded", and the table rounds each half up to a whole
        # dollar; the model follows the statute.
        amount_if_not_single = total_amount_if_not_single / where(separate, 2, 1)
        non_single_amount = amount_if_not_single * ~single
        # Tax Law 606(b)(3)(B) defines a household as a husband and wife, a
        # head of household, a surviving spouse, or an unmarried individual
        # for whom a deduction under IRC 151(c) is not "allowable to another
        # taxpayer". Only a single filer is excluded for being claimable; the
        # other households count only the exemptions they are entitled to.
        # The IT-201 instructions say at line 40, "If you marked the Yes box at
        # item C ... you do not qualify for this credit", for every return; the
        # model follows the statute.
        dependent_filer = tax_unit("head_or_spouse_is_dependent_elsewhere", period)
        return where(dependent_filer & single, 0, single_amount + non_single_amount)
