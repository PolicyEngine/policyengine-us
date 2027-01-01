from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.assistance_unit._other_adults import (
    other_adults,
)


class tx_tanf_outside_adult(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Adult at home outside the Texas TANF certified group"
    documentation = (
        "An adult whose tax return holds no child, such as a grown child or a "
        "grandparent of the family, if each child in the SPM unit is shown not to be "
        "theirs. A child whom a grandparent claims is on the return of the parent whom "
        "the IDs name, if that parent files. parent_1_id and parent_2_id show it if "
        "they name two other parents, or make the adult a brother, sister, "
        "grandparent, aunt or uncle of the child. A filer who reports zero "
        "own children is also outside unless named as a parent or married "
        "to the caretaker. Without such answers ages can indicate it: less "
        "than 12 years older than the child, or less than 16 and at least 16 years "
        "younger than the filer who claims the child, without "
        "own_children_in_household, or at least 20 years older than that filer. These "
        "ages are assumptions. own_children_in_household doesn't show that the older "
        "adult is a parent, because a grandparent counts the child's parent there. "
        "Both parent IDs do, and so does is_unmarried_partner_of_household_head. "
        "The adult's spouse and grown dependents on the same "
        "return are outside too. Nobody is outside if a parent is under the child age "
        "limit or receives SSI. An adult whom the parents can claim "
        "(claimable_as_dependent_on_another_return), or on whose return nobody has "
        "income beyond the work expense, isn't either, because the model has no "
        "deduction for their needs (A-1424)."
    )
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-220-tanf",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-104",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-403",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1420-types-deductions",
    )
    defined_for = StateCode.TX

    def formula_2016_01_01(person, period, parameters):
        outside, _ = other_adults(person, period, parameters)
        return outside
