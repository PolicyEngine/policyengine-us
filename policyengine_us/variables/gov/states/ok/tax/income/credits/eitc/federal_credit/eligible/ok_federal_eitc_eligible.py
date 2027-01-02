from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import eitc_filing_status_eligible
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)
from policyengine_us.variables.household.demographic.tax_unit.surviving_spouse_eligible import (
    relationship_to_head,
)


class ok_federal_eitc_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for federal EITC for the Oklahoma EITC computation"
    definition_period = YEAR
    reference = (
        # 68 O.S. 2357.43
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=407197",
        # 2026 Form 511-EIC, eligibility under the 2020 federal rules
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-EIC.pdf#page=1",
        # IRC 32(c)(1)(E), the filer's and spouse's identification numbers
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-E",
    )
    defined_for = StateCode.OK
    documentation = """
    Overall eligibility for federal EITC using FROZEN 2020 parameters.

    This combines all eligibility tests for the Oklahoma EITC computation:
    1. Demographic eligibility (age requirements)
    2. Investment income eligibility (must be <= $3,650 in 2020)
    3. Filing status (separate filers generally not eligible in 2020)
    4. Identification (the filer and any spouse need a Social Security number)

    Note: Uses 2020 federal eligibility rules from tax year 2022 (HB 2962,
    section 2), and for 2020 itself. For 2021 and for years before 2020 it
    is the federal eligibility for that year.
    """

    def formula(tax_unit, period, parameters):
        p_ok = parameters(period).gov.states.ok.tax.income.credits.earned_income
        # HB 2962 freezes the federal requirements at 2020 law from 2022.
        # Before that, the credit is 5% of the federal credit as allowed.
        if not p_ok.uses_2020_federal_law:
            return tax_unit("eitc_eligible", period)
        # Use FROZEN 2020 parameters per Oklahoma statute
        eitc = parameters.gov.irs.credits.eitc("2020-01-01")
        # Check investment income eligibility
        investment_income_eligible = tax_unit(
            "ok_federal_eitc_investment_income_eligible", period
        )
        # Check demographic (age) eligibility
        demographic_eligible = tax_unit("ok_federal_eitc_demographic_eligible", period)
        # The frozen 2020 law predates the separated-spouse exception.
        marital_eligible = eitc_filing_status_eligible(
            tax_unit,
            period,
            parameters,
            separate_filer_eligible=eitc.eligibility.separate_filer,
        )
        from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
            reported,
        )

        # In 2020 IRC 32(d) incorporated all of 7703, including the parent
        # living apart rule in 7703(b). Apply the default per return.
        person = tax_unit.members
        status = tax_unit("filing_status", period)
        head_of_household = status == status.possible_values.HEAD_OF_HOUSEHOLD
        apart = "eitc_spouses_lived_apart_last_six_months"
        lived_apart = where(
            reported(tax_unit, apart, period),
            tax_unit(apart, period),
            tax_unit.any(
                person("is_tax_unit_head_or_spouse", period)
                & person("is_separated", period)
            ),
        )
        # IRC 7703(b)(1) requires a child under 152(f)(1), even if grown.
        # Inferred head of household status can come from another relative.
        # Use entered status or the head's child count only if the IDs
        # don't show a different relationship.
        dependent = person("is_tax_unit_dependent", period)
        heads_child, other_relative = relationship_to_head(person, period)
        # A direct link to the head suffices on its own. For an unlinked
        # dependent, each linked child at home already uses one count,
        # including children who file their own returns.
        head = person("is_tax_unit_head", period)
        child_indicated = reported(tax_unit, "filing_status", period) | tax_unit.any(
            head
            & (
                person("own_children_in_household", period)
                > linked_child_count(person, period)
            )
        )
        # Two distinct parents other than the couple rule out the inference.
        # A parent on the spouse's return can establish a stepchild.
        person_id = person("person_id", period)
        spouse_id = person.marital_unit.sum(person_id) - person_id
        heads_spouse = person.tax_unit.max(where(head, spouse_id, 0))
        first = person("parent_1_id", period)
        second = person("parent_2_id", period)
        other_parents = (
            (first != 0)
            & (second != 0)
            & (first != second)
            & (first != heads_spouse)
            & (second != heads_spouse)
        )
        possible_child = tax_unit.any(
            dependent
            & (
                heads_child
                | (tax_unit.project(child_indicated) & ~other_relative & ~other_parents)
            )
            & (person("age", period) < person.tax_unit("age_head", period))
            & person("is_related_to_head_or_spouse", period)
            & person("eitc_child_lived_with_taxpayer_more_than_half_year", period)
            & ~person("is_parent_or_grandparent_of_filer_or_spouse", period)
        )
        # Under 152(e) the other parent may claim the child, leaving
        # no listed dependent on this return.
        considered_unmarried = (
            head_of_household
            & lived_apart
            & (~tax_unit.any(dependent) | possible_child)
        )
        spouse_on_other_return = tax_unit(
            "eitc_childless_filer_with_spouse_on_another_return", period
        )
        marital_eligible &= ~spouse_on_other_return | considered_unmarried
        # IRC 32(c)(1)(E) and 32(m), part of the 2020 law: the filer and any
        # spouse need a social security number valid for the EITC.
        filer_has_ssn = tax_unit("filer_meets_eitc_identification_requirements", period)
        return (
            demographic_eligible
            & investment_income_eligible
            & marital_eligible
            & filer_has_ssn
        )
