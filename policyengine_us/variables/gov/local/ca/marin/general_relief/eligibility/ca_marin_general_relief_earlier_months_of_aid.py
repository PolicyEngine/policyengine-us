from policyengine_us.model_api import *


def _set_prior_aid(holder, period, array):
    # Section 1.5 counts the current month in the rolling twelve. With
    # only an opening balance, assume the latest possible prior months.
    # Explicit monthly balances can specify earlier expirations instead.
    for month in period.get_subperiods(MONTH):
        remaining = MONTHS_IN_YEAR - month.start.month
        set_input_dispatch_by_period(holder, month, np.minimum(array, remaining))


class ca_marin_general_relief_earlier_months_of_aid(Variable):
    value_type = int
    entity = Person
    label = "Earlier months of aid counted toward the Marin County General Relief limit"
    definition_period = MONTH
    quantity_type = STOCK
    set_input = _set_prior_aid
    unit = "month"
    default_value = 0
    documentation = (
        "Enter months of General Relief or Assistance in this month's 12-month "
        "period that the model cannot count, including aid before January of "
        "this year and aid from other counties. Reduce the entry as old months "
        "leave the period. Exclude work-exempt months and months already "
        "counted by the model. Zero means no additional months were reported. "
        "A yearly entry counts aid immediately before January. For example, "
        "four months means September through December of the prior year. "
        "They leave the rolling period one by one from September (Section 1.5)."
    )
    reference = "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=10"
