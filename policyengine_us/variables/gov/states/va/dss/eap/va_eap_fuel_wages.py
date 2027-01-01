from policyengine_us.model_api import *


class va_eap_fuel_wages(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    quantity_type = STOCK
    unit = USD
    default_value = -1
    label = "Gross wages in the month before the Virginia EAP fuel application"
    documentation = (
        "For the benefit year, enter gross pay for the calendar month before "
        "the application month, September or October of the previous year. "
        "Zero reports a month without pay. Under Manual C.5.a.1, multiply "
        "weekly pay by 4.3 or biweekly pay by 2.15. For irregular pay, use "
        "the monthly average over the period just before application. "
        "If any member aged 19 or older with benefit-year wages has no entry, "
        "the whole household uses benefit-year wages. Pay of a member aged 18 "
        "or younger doesn't count, because that member was under 18 at the "
        "application. Other income stays the benefit year's. If a member's pay "
        "fell since, that member's other income and TANF count only above the "
        "pay that was lost. A household whose SSI establishes last fall's "
        "income keeps that result."
    )
    reference = (
        # PDF pages 37-38
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/eap/Complete_Manual.pdf#page=37",
    )
