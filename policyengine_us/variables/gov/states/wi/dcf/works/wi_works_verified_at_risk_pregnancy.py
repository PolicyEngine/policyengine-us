from policyengine_us.model_api import *


class wi_works_verified_at_risk_pregnancy(Variable):
    value_type = bool
    entity = Person
    label = "Medically verified at-risk pregnancy preventing work"
    definition_period = MONTH
    documentation = (
        "A qualified physician verified that the pregnancy is at risk and "
        "makes the applicant unable to work in this month."
    )
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/148/1m/a/2",
        "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/07/7.4.4_At_Risk_Pregnancy.htm",
    )
