from policyengine_us.model_api import *


class mother_had_medicaid_at_birth(Variable):
    value_type = bool
    entity = Person
    label = (
        "Mother received Medicaid services, or qualifying CHIP pregnancy services, "
        "at this person's birth"
    )
    definition_period = ETERNITY
    documentation = (
        "Whether, for the date of this person's birth, the mother was eligible "
        "for and received services covered by Medicaid. Being enrolled without "
        "receiving a covered service for that date is not enough. In every "
        "state, answer true if her Medicaid was granted retroactively or was "
        "limited to an emergency. Also answer true if the services were covered "
        "by the state's CHIP plan as a targeted low-income pregnant woman and "
        "household income was at or below the state's Medicaid limit for "
        "infants. Other CHIP coverage does not count. This is a fact about the "
        "birth, so it does not change from year to year. Leave it false when "
        "unknown, and the person is tested for Medicaid on current income and "
        "circumstances."
    )
    # 42 CFR 435.117(b)(1).
    reference = "https://www.ecfr.gov/current/title-42/section-435.117"
