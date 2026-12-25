from policyengine_us.model_api import *


class va_ui_base_period_wages(Variable):
    documentation = """
    Total insured wages paid in the regular Virginia UI base period, the first
    four of the last five completed calendar quarters before the benefit year.

    Insured wages are pay for work that Virginia's unemployment insurance law
    covers, commissions, bonuses, tips, back pay, dismissal pay and severance
    included (§ 60.2-229(A)). Put back pay in the quarters in which it would
    have been earned, and severance on the last day of work unless the employer
    allocates it otherwise. Do not stop at $8,000 a year: that limit is "for
    purposes of taxes only" (§ 60.2-229(B)).

    Two kinds of claim also use other wages:
    - On a claim based on federal service, count the service assigned to
      Virginia (5 U.S.C. §§ 8502(b) and 8521(b)). For military service, enter
      the pay and allowances in the federal schedule that § 8521(a)(2)
      describes, not actual pay or basic pay alone. Use the pay grade at the
      latest discharge or release, and the schedule that applied when the first
      claim for the new benefit year was filed.
    - On a combined-wage claim, count wages that other states transferred to
      Virginia (16VAC5-70-20).

    Leave out payments that § 60.2-229(B) says are not wages:
    - employer-plan payments for retirement, medical or hospital costs, death
      or private unemployment benefits, and for sickness or accident disability
      if received under a workers' compensation law;
    - sickness, disability or medical payments made more than six calendar
      months after the last month worked for that employer;
    - the employee's Social Security and Medicare tax, if the employer pays it
      without deducting it;
    - noncash pay for work outside the employer's trade or business;
    - payments, other than vacation or sick pay, made after the month the
      employee turns 65 for a period without work for that employer; and
    - cafeteria-plan payments that the Internal Revenue Code does not treat as
      wages.

    Leave out other states', federal and military wages that an earlier claim
    already used (16VAC5-70-20(D), 20 C.F.R. § 616.9(b)(1) and the Virginia
    Employment Commission's page). We found no such bar for plain Virginia
    wages. The question arises only if the earlier claim used the alternate
    base period, and the model counts whatever is entered.

    For a claim that continues past January 1, enter the same amount again for
    the new year. Left out, it grows with incomes.

    This is a direct input because PolicyEngine cannot derive base-period wages
    from annual data.
    """

    value_type = float
    entity = Person
    label = "Virginia UI base-period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-204/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-607/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter2/section60.2-229/",
        "https://law.lis.virginia.gov/admincode/title16/agency5/chapter70/section20/",
        "https://vec.virginia.gov/unemployed/benefits-information",
        "https://www.law.cornell.edu/cfr/text/20/616.9",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )
