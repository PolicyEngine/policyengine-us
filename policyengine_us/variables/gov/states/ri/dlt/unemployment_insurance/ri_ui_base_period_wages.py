from policyengine_us.model_api import *


class ri_ui_base_period_wages(Variable):
    documentation = """
    Wages paid in the base period for work that Rhode Island's unemployment
    insurance law covers. The base period is the first four of the last five
    completed calendar quarters before the benefit year (R.I. Gen. Laws
    § 28-42-3(3)).
    - Leave out any quarter already used to set up an earlier valid claim,
      whether or not that claim paid anything: "the base period shall not
      include any calendar quarter previously used to establish a valid claim
      for benefits" (§ 28-42-3(3)). This can come up when the earlier claim
      used the last four completed quarters, the alternate base period.
    - A worker who has received workers' compensation and is entitled to
      reinstatement under § 28-33-47, but whose position does not exist or is
      not available, uses the base period of a claim filed on the date of the
      injury (§ 28-42-3(3)).
    - Enter gross wages. Do not cap them at the taxable wage base, which limits
      employers' contributions.
    - On a claim based on federal civilian or qualifying military service,
      include the service assigned to Rhode Island, which counts as if its law
      covered it (5 U.S.C. §§ 8502(b) and 8521(b); ri_ui says which military
      amount to enter). On a combined-wage claim that Rhode Island pays,
      include the base-period wages that other states transfer (20 C.F.R.
      § 616.8(a)).

    Follow the same rules in ri_ui_high_quarter_wages and
    ri_ui_second_high_quarter_wages. This is a direct input that PolicyEngine
    cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Rhode Island UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.RI
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-42/28-42-3.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-11.htm",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
    )
