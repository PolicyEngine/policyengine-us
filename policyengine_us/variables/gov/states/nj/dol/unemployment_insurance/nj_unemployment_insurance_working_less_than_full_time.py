from policyengine_us.model_api import *


class nj_unemployment_insurance_working_less_than_full_time(Variable):
    value_type = bool
    entity = Person
    label = "New Jersey unemployment insurance claimant is working less than full-time"
    documentation = (
        "True when the claimant works not more than 80 percent of the hours "
        "worked according to the norm or custom of the claimant's occupation, "
        "profession, trade or industry in each week claimed "
        "(N.J.A.C. 12:17-6.2(b))."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://www.nj.gov/labor/myunemployment/assets/pdfs/UI_regs.pdf#page=72",
        "https://www.nj.gov/labor/myunemployment/help/faqs/reducebenefits.shtml",
        "https://www.nj.gov/labor/ea/help/employer_handbook/ui.shtml",
    )
    defined_for = StateCode.NJ
