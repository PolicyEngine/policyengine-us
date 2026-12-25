from policyengine_us.model_api import *


class hi_ui_quarters_with_wages(Variable):
    documentation = """
    Number of base-period calendar quarters in which wages for insured
    work were paid, used in the HRS § 383-29(a)(5) two-quarter test. Count the
    same period and the same work as hi_ui_base_period_wages describes. Leave
    out a quarter whose wages were already used to establish an earlier benefit
    year (HRS § 383-29(a), last paragraph; HAR § 12-5-23(a)).

    PolicyEngine cannot derive quarterly wages from annual data, so this is a
    direct input rather than a computed value; populate it through the
    household calculator, test fixtures or a reform. Defaults to zero, so it is
    inert in microsimulation until supplied.
    """

    value_type = int
    entity = Person
    label = "Hawaii UI base period quarters with wages"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.HI
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0383/HRS_0383-0029.htm",
        # HAR § 12-5-23(a): wages already used
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=15",
        "https://labor.hawaii.gov/ui/files/2013/01/AdminRuleCh5-Title12.pdf#page=16",
        # Federal service on a claim based on it
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
