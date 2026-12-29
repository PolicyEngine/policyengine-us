from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.household.demographic.person.is_irs_qualifying_child import (
    fails_child_relationship_test,
)


class ky_family_size_tax_credit_family_size(Variable):
    value_type = int
    entity = TaxUnit
    label = "Kentucky family size tax credit family size"
    documentation = (
        "The filer, a spouse, and the qualifying dependent children, before "
        "the cap of four people. A child in the tax unit who is not its "
        "dependent is taken as a child whose claim the custodial parent "
        "released to the other parent, and counts. Enter "
        "is_tax_unit_dependent: false for that child. Before 2015 the family "
        "size is the tax unit's size."
    )
    definition_period = YEAR
    reference = "https://apps.legislature.ky.gov/law/statutes/statute.aspx?id=49188"
    defined_for = StateCode.KY

    def formula(tax_unit, period, parameters):
        # The filing status and dependent tests below are not available
        # before the first modeled year, so the family size is everyone in
        # the tax unit.
        if period.start.year < FIRST_MODELED_YEAR:
            return tax_unit("tax_unit_size", period)
        # KRS 141.066(1)(e) sets the family size from the filer, a spouse
        # and "qualifying dependent children", which (1)(b) defines as
        # qualifying children under IRC 152(c). Other dependents, such as a
        # 19-year-old who is not a student, do not count.
        # (1)(d): a qualifying married couple is "a husband and wife living
        # together who file a joint return or separately on a combined
        # return", so spouses who file separate federal returns still count
        # as two. ky_filing_status is JOINT for both.
        filing_status = tax_unit("ky_filing_status", period)
        married = filing_status == filing_status.possible_values.JOINT
        filers = where(married, 2, 1)
        person = tax_unit.members
        qualifying_child = person("is_irs_qualifying_child", period)
        # (1)(b) "includes a child who lives in the household but cannot be
        # claimed as a dependent if the provisions of 26 U.S.C. sec. 152(e)(2)
        # and 152(e)(4) apply": the custodial parent released the claim to
        # the other parent. That child is in the tax unit and is not its
        # dependent. The age and relationship tests of IRC 152(c) still
        # apply.
        not_claimed_here = ~(
            person("is_tax_unit_head_or_spouse", period)
            | person("is_tax_unit_dependent", period)
        )
        p = parameters(period).gov.irs.dependent.ineligible_age
        age_limit = where(
            person("is_full_time_student", period), p.student, p.non_student
        )
        meets_age_test = (person("age", period) < age_limit) | person(
            "is_permanently_and_totally_disabled", period
        )
        released_child = (
            not_claimed_here
            & meets_age_test
            & ~fails_child_relationship_test(person, period)
        )
        return filers + tax_unit.sum(qualifying_child | released_child)
