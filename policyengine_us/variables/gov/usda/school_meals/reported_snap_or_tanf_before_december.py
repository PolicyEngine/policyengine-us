from policyengine_us.model_api import *

REPORTED_RECEIPT = ("receives_snap", "receives_tanf")
JANUARY_TO_JUNE = 6


def receipt_months_before_december(spm_unit, period):
    """Months from January to June, and from July to December, that reported
    SNAP or TANF covers in a unit that reports none in December.

    A determination lasts through the school year, which ends on June 30, so
    receipt covers its first month in each half of the year and the months
    after it in that half. Both are zero for a unit that reports receipt in
    December, which the yearly read of the two flags already counts.
    """
    received = reported_by_month(spm_unit, period, REPORTED_RECEIPT)
    covered = []
    for half in (received[:JANUARY_TO_JUNE], received[JANUARY_TO_JUNE:]):
        months = np.zeros(spm_unit.count, dtype=int)
        for index, reported in enumerate(half):
            starts = (months == 0) & reported
            months = where(starts, JANUARY_TO_JUNE - index, months)
        covered.append(where(received[-1], 0, months))
    return covered


class reported_snap_or_tanf_before_december(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Reported SNAP or TANF receipt that ended before December"
    definition_period = YEAR
    documentation = (
        "Whether the unit reports SNAP or TANF receipt in a month of the year "
        "and none in December. A yearly read of the monthly flags gives "
        "December alone, so the list of programs that qualify children for "
        "free school meals names this variable beside them."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-245.6#p-245.6(c)(1)",
        "https://www.law.cornell.edu/uscode/text/42/1758#b_9_C",
    )

    def formula(spm_unit, period, parameters):
        before_july, from_july = receipt_months_before_december(spm_unit, period)
        return before_july + from_july > 0
