from policyengine_us.model_api import *


class ct_ui_in_loco_parentis_claimant_id(Variable):
    documentation = """
    Person ID of the Connecticut UI claimant who stands in loco parentis to
    this person, such as a legal guardian or a relative raising the child in
    place of a parent. A three-judge federal court (365 F. Supp. 1164, 1170, D.
    Conn. 1973) declared that the word "children" in Conn. Gen. Stat. § 31-234
    "includes those to whom the statute's eligible individual stand in loco
    parentis". CT DOL's benefits guide tells a claimant who acts "as a legal
    guardian for a child, or act in the place of a mother or father" and is
    that child's whole or main support to submit a Dependency form to claim the
    child. When the ID names the head or spouse of this person's tax unit,
    ct_ui_dependent_allowance counts this person for that claimant alone,
    whatever its parent IDs name, so the other spouse does not count it even
    when both receive benefits (§ 31-234: "only one of them shall be entitled
    to a dependency allowance with respect to any child or stepchild"). The
    age, student or disability test, tax-unit dependency, the same support
    test as for shared children (the model uses more than half when a
    positive share or both positive costs and a payment are reported),
    the five-dependent limit and the limit of 100% of the benefit rate
    still apply. Without a positive current share, the latest support
    figures carry forward. With positive costs, a blank payment keeps
    the dependent child eligible and an explicit zero excludes the child.
    An ID that names anyone else credits no one,
    and the parent IDs then decide. If the claimant it names is not monetarily
    eligible (ct_ui_monetarily_eligible), for example for failing the
    § 31-236(a)(8) test for a later benefit year
    (ct_ui_meets_requalifying_test), no one counts this person, even if the
    other spouse is paid. If that claimant is monetarily eligible but is paid
    no benefits, because weeks_unemployed is zero or weekly earnings leave
    nothing payable, ct_ui_dependent_allowance still counts this person for
    that claimant, but ct_ui pays no allowance, and the other spouse still does
    not count this person. In both situations, not letting the other spouse
    count this person is the model's choice. Also enter the ID of the spouse who
    alone is the child's main support, so that the child does not pass to the
    other spouse. The model takes this as a direct
    input and does not test the parental role. Defaults to -1, meaning that no
    claimant is designated.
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
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-236",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )
