from policyengine_us.model_api import *


class aca_magi(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA-related modified AGI for this tax unit"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/36B#d_2",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-1#e_1",
    )
    documentation = (
        "Household income for the premium tax credit (IRC 36B(d)(2), 26 CFR "
        "1.36B-1(e)(1)): the taxpayer's modified AGI, both spouses' on a "
        "joint return, plus that of other members of the tax family. It is "
        "medicaid_magi's AGI plus MAGI additions, without the tax-exempt "
        "interest and Social Security of the return's dependents who are "
        "outside the tax family (is_aca_tax_family_member), floored at zero "
        "once. Those amounts are left out only on a return whose ACA "
        "filer can be claimed elsewhere, including a filer inferred to "
        "complete absent or partial head/spouse roles; otherwise this equals "
        "medicaid_magi. "
        "Tax unit AGI leaves dependents' income out. A dependent's tier 1 "
        "railroad benefits enter this calculation when the dependent is in "
        "the tax family and required to file."
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        files_return = person("is_aca_filer", period)
        family_member = person("is_aca_tax_family_member", period)
        outside_family = ~files_return & ~family_member
        needs_exclusion = tax_unit.any(outside_family)
        medicaid_magi = tax_unit("medicaid_magi", period)

        # Form 8962 line 2b includes the MAGI of dependents required to file.
        # Their railroad benefits are absent from both of the filer's MAGIs.
        railroad = person("railroad_social_security_equivalent_benefits", period)
        railroad_recipient = ~files_return & family_member & (railroad != 0)
        dependent_railroad = 0
        if railroad_recipient.any():
            required_to_file = person("medicaid_person_is_required_to_file", period)
            dependent_railroad = tax_unit.sum(
                where(railroad_recipient & required_to_file, railroad, 0)
            )
        needs_adjustment = needs_exclusion | (dependent_railroad != 0)
        if not needs_adjustment.any():
            return medicaid_magi
        excluded = tax_unit.sum(
            outside_family
            * (
                person("tax_exempt_interest_income", period)
                + person("social_security", period)
            )
        )
        # medicaid_magi's AGI plus additions, before its zero floor, so a
        # negative excluded amount is removed before the floor too.
        additions = parameters(period).gov.hhs.medicaid.income.modification
        unfloored = tax_unit("adjusted_gross_income", period) + add(
            tax_unit, period, additions
        )
        # Keep supplied Medicaid MAGI when no income adjustment is needed.
        return where(
            needs_adjustment,
            max_(0, unfloored - excluded + dependent_railroad),
            medicaid_magi,
        )
