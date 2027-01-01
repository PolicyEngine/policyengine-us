from policyengine_us.model_api import *


class oh_ui_base_period_wages(Variable):
    documentation = """
    Covered remuneration for all qualifying weeks in the new claim's regular
    base period (the first four of the last five completed calendar quarters).
    Enter pay for the same weeks that oh_ui_qualifying_weeks counts.
    - After an earlier Ohio benefit year: leave out any quarter that was in
      that year's base period, regular or alternate. "No calendar quarter in a
      base period or alternate base period shall be used to establish a
      subsequent benefit year" (ORC 4141.01(Q)(2)). Include other pay in this
      base period, even from before that year began. oh_ui explains the
      separate test of work and pay since that year began.
    - Covered work: jobs under Ohio's unemployment law. On a claim based on
      federal civilian or military service, also include the service assigned
      to Ohio (5 U.S.C. 8502(b) and 8521(b)). For military service, enter the
      pay and allowances in the federal schedule that 5 U.S.C. 8521(a)(2)
      describes, not actual pay or basic pay alone; oh_ui says which schedule
      and pay grade.
    - Notice, separation, vacation or holiday pay: if it is allocated to weeks
      in this base period, it can count here (ORC 4141.31(A)). Leave out the
      payments that oh_ui lists as not remuneration (ORC 4141.01(H)(1)).
    - A claim that continues past January 1: enter the same amount again for
      the new year. Left out, it grows with incomes, which can raise the
      benefit and change the result of the minimum average weekly wage test.

    PolicyEngine cannot derive this from annual data, so this is a direct
    input; populate it through the household calculator or a test fixture.
    """

    value_type = float
    entity = Person
    label = "Ohio UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-4141.01",
        "https://codes.ohio.gov/ohio-revised-code/section-4141.31",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
