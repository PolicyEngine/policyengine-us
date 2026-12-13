from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import railroad_benefits_by_receipt_month


def countable_railroad_award(person, period):
    _, average_award, dated_award = railroad_benefits_by_receipt_month(
        person, period, spread_undated=False
    )
    year = period.this_year
    total_awards = average_award * 12
    other_lump_sum = max_(person("railroad_benefits_nonretroactive_lump_sum", year), 0)
    expenses = max_(
        person("wy_ccap_railroad_death_benefits_used_for_expenses", year), 0
    )
    exempt = min_(total_awards, min_(expenses, other_lump_sum))
    # The inputs report annual death expenses. Apply their exempt share
    # across the award dates when the year has multiple payments.
    return dated_award * (1 - exempt / where(total_awards > 0, total_awards, 1))


class wy_ccap_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    label = "Railroad benefits counted by Wyoming child care"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WY
    reference = (
        "https://rules.wyo.gov/DownloadFile.aspx?source_id=24638&source_type_id=81&doc_type_id=110&include_meta_data=Y&file_type=pdf&filename=24638.pdf&token=189087205215053222164006221008072207044097222254",
    )

    adds = ["railroad_benefits_excluding_retroactive_lump_sum"]
