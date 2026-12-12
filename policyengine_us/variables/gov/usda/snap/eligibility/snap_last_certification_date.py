from policyengine_us.model_api import *


class snap_last_certification_date(Variable):
    value_type = date
    entity = SPMUnit
    definition_period = MONTH
    label = "Date of the household's most recent SNAP certification or recertification"
    documentation = (
        "Supply the date of the current certification for each benefit month. "
        "When unavailable, the calculation treats the household as newly "
        "certified at the start of the benefit month."
    )
    # PDF pages 2-3
    reference = "https://www.ncdhhs.gov/efs-fnsep-14-2025a2/download?attachment=#page=2"

    def formula(spm_unit, period, parameters):
        return np.full(spm_unit.count, period.start.date, dtype="datetime64[D]")


def snap_certification_dates(spm_unit, period):
    """Use the benefit month's first day for each unreported certification."""
    dates = spm_unit("snap_last_certification_date", period)
    # When another unit supplies a date, Core fills omitted rows with day zero.
    missing = np.isnat(dates) | (dates == np.datetime64(0, "D"))
    return np.where(missing, np.datetime64(period.start.date), dates)
