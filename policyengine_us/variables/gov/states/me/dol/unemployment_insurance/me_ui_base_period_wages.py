from policyengine_us.model_api import *


class me_ui_base_period_wages(Variable):
    documentation = """
    Maine UI total base-period wages: wages for insured work in the four
    quarters of the claim's base period. This is a direct input because
    PolicyEngine cannot derive it from annual data.

    The regular base period is the first four of the last five completed
    calendar quarters. If the first of those five was in the base period of
    the claimant's previous benefit year, the base period is the last four
    completed quarters instead (26 M.R.S. § 1043(3)). Leave out wages in the
    base period of an earlier claim that was set up on an alternate base
    period: they "are not available for reuse in qualifying for any subsequent
    benefit years" (§ 1043(3-A)).

    A claimant who misses the base-period minimums in the regular base period
    gets a second look at "the last 4 completed calendar quarters", the alternate
    base period (§ 1043(3-A)). If the claim is set up on those quarters, enter
    their wages here and in me_ui_high_quarter_wages and
    me_ui_second_high_quarter_wages. The model can't see which quarters were
    entered and doesn't try the other base period by itself.

    Enter wages in the quarter they were paid: the base-period minimums ask
    what the claimant "has been paid" in the base period (§ 1192-A(2)(F)). The
    test for a claimant who received benefits in an earlier benefit year goes
    instead by pay earned for work done since that year began, paid yet or not
    (see me_ui).

    Insured work is work that Maine's law covers. On a claim based on federal
    civilian or qualifying military service, include the service assigned to
    Maine, which counts as if that law covered it (5 U.S.C. §§ 8502(b) and
    8521(b); me_ui says which military amount to enter). On a combined-wage
    claim that Maine pays, include the base-period wages that other states
    transfer to Maine (20 C.F.R. § 616.8(a)).

    Leave out the workers' compensation and occupational disease payments that
    § 1192-A(2)(F) names (39-A M.R.S. §§ 608 and 609, and §§ 54, 55, 188 and
    189 of former Title 39). That paragraph counts them as wages for insured
    work in deciding whether a claimant qualifies, but § 1043(19)(B) leaves
    workers' compensation out of the wages that set the weekly benefit amount
    (§ 1191(2)). The model uses the same inputs for both, so leaving them out
    is the model's choice. It can wrongly refuse a claimant who needs them to
    meet the base-period minimums. Such a claimant enters
    me_ui_monetarily_eligible as true, as that variable explains.

    Follow the same rules in me_ui_high_quarter_wages and
    me_ui_second_high_quarter_wages.
    """

    value_type = float
    entity = Person
    label = "Maine UI total base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.ME
    reference = (
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1043.pdf#page=2",
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1043.pdf#page=15",
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1192-A.pdf#page=2",
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1192-A.pdf#page=3",
        "https://www.mainelegislature.org/legis/Statutes/39-A/title39-Asec608.pdf",
        "https://www.mainelegislature.org/legis/Statutes/39-A/title39-Asec609.pdf",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
    )
