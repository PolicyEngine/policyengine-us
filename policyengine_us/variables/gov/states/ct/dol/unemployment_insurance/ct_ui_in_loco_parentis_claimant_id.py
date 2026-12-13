from policyengine_us.model_api import *


class ct_ui_in_loco_parentis_claimant_id(Variable):
    """Person ID of the Connecticut UI claimant who stands in loco parentis
    to this person, such as a legal guardian or a relative raising the child
    in place of a parent.
    Vaccarella v. Fusari, 365 F. Supp. 1164, 1170 (D. Conn. 1973)
    (three-judge court), declared that the word "children" in Conn. Gen.
    Stat. § 31-234 "includes those to whom the statute's eligible individual
    stand in loco parentis". CT DOL's benefits guide tells a claimant who
    acts "as a legal guardian for a child, or act in the place of a mother or
    father" and is that child's whole or main support to submit a Dependency
    form to claim the child. When the ID names the head or spouse of this
    person's tax unit, ct_ui_dependent_allowance counts this person for that
    claimant alone, whatever its parent IDs name, so the other spouse does
    not count it even when both receive benefits (§ 31-234: "only one of
    them shall be entitled to a dependency allowance with respect to any
    child or stepchild"). The age, student or disability test, tax-unit
    dependency (the model's proxy for whole or main support), the
    five-dependent limit and the limit of 100% of the benefit rate still
    apply. An ID that names anyone else credits no one, and the parent IDs
    then decide. The model takes this as a direct input and does not test
    the parental role. Defaults to -1, meaning that no claimant is
    designated.
    """

    value_type = int
    entity = Person
    label = "Person ID of Connecticut UI claimant standing in loco parentis"
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.CT
    reference = (
        "https://web.archive.org/web/20241110022841/https://law.justia.com/cases/federal/district-courts/FSupp/365/1164/1414386/",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-234",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )
