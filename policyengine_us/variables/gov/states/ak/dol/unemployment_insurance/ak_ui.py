from policyengine_us.model_api import *


class ak_ui(Variable):
    """Annual Alaska regular Unemployment Insurance benefit.

    Not modeled: the choice among the standard, alternate (AS 23.20.520(3))
    and extended (AS 23.20.376(a)) base periods, since the wage inputs describe
    whichever applies, and the AS 23.20.376(b) limit on benefits from wages
    before the standard base period; non-monetary eligibility;
    disqualifications; pension, severance, and workers' compensation offsets;
    Extended Benefits, training extensions, work sharing; infirm adult
    dependents; custody and support tests; mid-year dependent changes; claims
    filed before January 3, 2027, which keep their earlier benefit amounts; and
    the yearly increase in the maximum benefit after 2027 (HB 302, section 12).

    The 2027 benefit table and dependent allowance take effect only if the U.S.
    Secretary of Labor approves them, or finds approval unnecessary, by July 1,
    2027 (HB 302, section 17). A search on December 22, 2026 found no published
    determination; the state has announced them for claims from January 3, 2027.

    Dependent approximation: the head and the spouse each count every
    tax-unit dependent under 18. The law limits dependents to the claimant's
    unmarried child, stepchild, legally adopted child, or legal ward, so the
    model also counts dependent grandchildren, siblings, or other relatives
    without a court-ordered guardianship, and does not test marital status.

    Microsimulation limitation: wage, quarter, weekly-earnings, and claimed-week
    inputs default to zero and are not imputed, so this program is inert in
    dataset runs unless those inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "Alaska Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = (
        "https://www.akleg.gov/basis/statutes.asp#23.20.350",
        "https://www.akleg.gov/basis/statutes.asp#23.20.375",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.mba
        weekly = person("ak_ui_weekly_payable", period)
        weeks = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        maximum = person("ak_ui_maximum_benefit_amount", period)
        return min_(weekly * weeks, maximum)
