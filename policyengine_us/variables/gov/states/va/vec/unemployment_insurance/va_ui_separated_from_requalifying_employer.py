from policyengine_us.model_api import *


class va_ui_separated_from_requalifying_employer(Variable):
    documentation = """
    Whether the claimant lost the job, or had its hours cut, after doing the
    work entered in va_ui_days_worked_for_one_employer_since_prior_benefit_year
    and va_ui_hours_worked_for_one_employer_since_prior_benefit_year. It must
    be the same employer. Va. Code § 60.2-614 asks that a claimant who did that
    work "subsequently became totally or partially separated from such
    employment", so a job that goes on unchanged does not meet the test,
    however much work it holds.

    Enter the work only up to the latest separation from that employer. A
    claimant who worked thirty days, was laid off and was then called back for
    five more days enters thirty days and true: going back does not undo a test
    already met. After a separation that came before either count was reached,
    more work helps only once another separation follows it.

    The Virginia Employment Commission's handbook says that a separation "can
    be due to a quit, discharge, leave of absence, suspension, or layoff".
    Whether a leave of absence, a suspension or a labor dispute counts for this
    test is not settled. This test does not ask who was at fault. Virginia can
    deny benefits for a quit or a discharge under another section, which the
    model leaves out.

    Leave it false if Virginia paid no benefits in an earlier benefit year. A
    later year without its own value keeps the last one entered. This is a
    direct input: PolicyEngine cannot derive it from annual data.
    """

    value_type = bool
    entity = Person
    label = "Separated from the employer that meets Virginia's UI requalifying test"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-614/",
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-618/",
        # PDF page 85 (part-time work, on the same words in § 60.2-618)
        "https://vec.virginia.gov/sites/default/files/documents/effectiveUiAdjudication.pdf#page=85",
        # PDF page 18 (separation)
        "https://www.vec.virginia.gov/sites/default/files/documents/VEC%20Claimant%20Handbook.pdf#page=18",
    )
