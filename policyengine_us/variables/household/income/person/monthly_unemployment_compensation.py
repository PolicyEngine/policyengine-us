from policyengine_us.model_api import *


class monthly_unemployment_compensation(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    # Keep the yearly missing value from being divided by twelve.
    quantity_type = STOCK
    default_value = -1
    label = "Unemployment compensation received in the month"
    documentation = (
        "SNAP, SSI and Pennsylvania's cash aid can use this entry. "
        "Keep actual annual unemployment_compensation unchanged. For each person "
        "with varying pay, enter all twelve months including zeros for both "
        "wages and unemployment pay if received. SSI averages both sources "
        "if a positive source has an incomplete year. For SNAP, convert regular "
        "pay for full months using weekly pay × 4.3 ($480 × 4.3 = $2,064) or fortnightly pay "
        "× 2.15 instead of counting individual paydays, subject to state "
        "averaging under 7 CFR 273.10(c)(2)(i) and (3). SNAP checks each "
        "person's sources separately. Missing months (-1) or a converted "
        "total more than $1 from the annual amount trigger annual averaging. "
        "At $480 a week, twelve converted months total $24,768 but 52 weeks "
        "total $24,960, so SNAP averages the actual annual amount. For steady "
        "pay or if the state averages income, leave the monthly entries blank."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(3)",
    )
