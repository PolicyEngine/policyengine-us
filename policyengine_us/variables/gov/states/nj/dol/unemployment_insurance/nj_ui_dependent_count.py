from policyengine_us.model_api import *


class nj_ui_dependent_count(Variable):
    """Number of the claimant's dependents under N.J.S.A. 43:21-3(c)(2)(B): an
    unemployed spouse; an unemployed unmarried child (including a stepchild or
    legally adopted child) under 19; an unemployed unmarried child under 22
    attending an educational institution full time; and an unemployed
    unmarried disabled adult child whose blindness or disability began before
    22. The formula counts at most three. Enter 0 if the claimant's spouse was
    employed during the week the claimant filed the initial claim; N.J.S.A.
    43:21-3(c)(2)(B) then removes the whole dependency allowance, children
    included. When both spouses establish claims, the statute entitles only
    one to dependency benefits: enter the dependents for that spouse and 0 for
    the other. This direct input cannot be derived from annual household data,
    which do not show a dependent's unemployment, school enrollment or
    disability onset, or which spouse takes the award; it defaults to 0.
    """

    value_type = int
    entity = Person
    label = "New Jersey UI qualifying dependent count"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.NJ
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/40032/41223?f=templates$fn=document-frameset.htm",
        "https://www.nj.gov/labor/myunemployment/before/about/howtoapply/dependencybenefits.shtml",
    )
