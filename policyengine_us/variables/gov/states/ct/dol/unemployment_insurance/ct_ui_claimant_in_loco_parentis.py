from policyengine_us.model_api import *


class ct_ui_claimant_in_loco_parentis(Variable):
    """Whether the Connecticut UI claimant, the head or spouse of this
    person's tax unit, stands in loco parentis to this person, such as a
    legal guardian or a relative raising the child in place of a parent.
    Vaccarella v. Fusari, 365 F. Supp. 1164, 1170 (D. Conn. 1973)
    (three-judge court), declared that the word "children" in Conn. Gen.
    Stat. § 31-234 "includes those to whom the statute's eligible individual
    stand in loco parentis". CT DOL's benefits guide tells a claimant who
    acts "as a legal guardian for a child, or act in the place of a mother or
    father" and is that child's whole or main support to submit a Dependency
    form to claim the child. When true, ct_ui_dependent_allowance counts
    this person as the claimant's child whatever its parent ids name;
    the age, student or disability test, tax-unit dependency (the model's
    proxy for whole or main support), the five-dependent limit and the limit
    of 100% of the benefit rate still apply. The model takes this as a
    direct input and does not test the parental role. Defaults to false.
    """

    value_type = bool
    entity = Person
    label = "Connecticut UI claimant stands in loco parentis to this person"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.CT
    reference = (
        "https://web.archive.org/web/20241110022841/https://law.justia.com/cases/federal/district-courts/FSupp/365/1164/1414386/",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-234",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )
