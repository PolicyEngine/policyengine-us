from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ccap.co_ccap_child_in_part_time_care import (
    FIRST_GRADE_AGE,
)
from policyengine_us.variables.gov.states.co.ccap.rates.co_ccap_full_time_daily_rate import (
    rate_county,
)
from policyengine_us.variables.gov.states.co.ccap.rates.co_ccap_provider_type import (
    COCCAPProviderType,
)
from policyengine_us.variables.gov.states.co.ccap.rates.co_ccap_quality_tier import (
    COCCAPQualityTier,
)


class co_ccap_daily_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = (
        "Colorado Child Care Assistance Program daily rate for the child's care unit"
    )
    defined_for = StateCode.CO
    reference = (
        # 8 CCR 1403-1 3.130(C), PDF page 119.
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=119",
        # Each county rate plan lists the PT, FTPT and FTFT rates CHATS pays.
        "https://drive.google.com/drive/folders/1YSLL5Sn32NyKbp8Z0063ldFbAhQwfHW_",
    )

    def formula(person, period, parameters):
        full_time_rate = person("co_ccap_full_time_daily_rate", period)
        unit = person("co_ccap_care_unit", period)
        # For regular care, the county plans round each unit's rate half up to the cent: a
        # $63.50 full-time rate pays $34.93 part time (63.50 x 0.55 = 34.925),
        # where rounding half to even would pay $34.92.
        # Working in whole cents keeps the halves exact.
        cents = np.round(full_time_rate * 100) * np.round(unit * 100) / 100
        regular = np.floor(cents + 0.5) / 100

        # The after-school price already covers a part-time day. Reported
        # hours or days do not rule it out as they do for the fee imputation.
        p = parameters(period).gov.states.co.ccap.rates
        year = period.this_year
        after_school = (
            person("is_in_k12_school", year)
            & (person("age", year) >= FIRST_GRADE_AGE)
            & (person("after_school_expenses", year) > 0)
            & (person("co_ccap_childcare_charges", period) == 0)
            & (unit == p.care_unit.amounts[0])
            & (
                person("co_ccap_provider_type", period)
                == COCCAPProviderType.LICENSED_CENTER
            )
            & (person("co_ccap_quality_tier", period) == COCCAPQualityTier.TIER_1_2)
        )
        # Only counties with a separate price appear in this table.
        rates = p.after_school.TIER_1_2
        county = rate_county(person, period)
        for name in rates:
            rate = rates[name]
            regular = where(after_school & (county == name) & (rate > 0), rate, regular)
        return regular
