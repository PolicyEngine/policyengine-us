from policyengine_us.model_api import *


class is_va_100_percent_permanent_service_connected_disabled_veteran(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    label = "Veteran with a VA permanent service-connected disability rating of 100%"
    documentation = (
        "Records the VA and service determination for Maine's additional credit. "
        "The person served on active duty in the U.S. Armed Forces and, if "
        "discharged, retired or separated, left under conditions other than "
        "dishonorable. The VA assigned a rating at 100% for one or more "
        "service-connected disabilities rated permanent.\n\n"
        "A lower rating paid at 100% through individual unemployability, a "
        "temporary 100% rating, or a non-service-connected permanent disability "
        "pension does not establish this fact. No VA cash payment is required. "
        "Use the actual VA and service determination. General veteran status, "
        "broader disability flags, and payment amounts cannot establish this fact. "
        "The false default is a model assumption for missing information."
    )
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5219-KK.html",
        "https://legislature.maine.gov/statutes/36/title36sec653.html",
        # PDF pages 2-3.
        "https://www.maine.gov/revenue/sites/maine.gov.revenue/files/inline-files/25_1040me_sch_ptfc_fillable.pdf#page=2",
    )
