from policyengine_us.model_api import *


class wa_rca_orr_eligibility_date(Variable):
    value_type = date
    entity = Person
    definition_period = ETERNITY
    default_value = date.min
    label = "Date of ORR eligibility for Washington Refugee Cash Assistance"
    documentation = (
        "The date the person qualified for federal refugee resettlement "
        "services, such as the US entry date for refugees or the status grant "
        "date for asylees. When omitted, Washington RCA uses "
        "years_since_us_entry as of the start of each benefit month to "
        "estimate the cohort. Supply the date to keep the same cohort "
        "across multiple benefit months."
    )
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-466-0120"
