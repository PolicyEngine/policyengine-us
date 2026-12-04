from policyengine_us.model_api import *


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

    def formula(person, period, parameters):
        gross = max_(person("railroad_benefits", period), 0)
        retirement_award = max_(
            person("railroad_benefits_retroactive_lump_sum", period), 0
        )
        other_lump_sum = max_(
            person("railroad_benefits_nonretroactive_lump_sum", period), 0
        )
        lump_sums = min_(gross, retirement_award + other_lump_sum)
        expenses = max_(
            person("wy_ccap_railroad_death_benefits_used_for_expenses", period), 0
        )
        exempt = min_(lump_sums, min_(expenses, other_lump_sum))
        recurring = person("railroad_benefits_excluding_retroactive_lump_sum", period)
        return recurring + lump_sums - exempt
